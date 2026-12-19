"""Provider contracts using synthetic events, a private temporary cache and fake HTTPS."""

import json
import os
import unittest
from datetime import datetime, timezone
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from quotaglow import providers

NOW = int(datetime(2025, 12, 31, 22, 28, tzinfo=timezone.utc).timestamp())


class ProviderTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name) / "quotaglow"
        env = patch.dict(os.environ, {"XDG_CACHE_HOME": temp.name}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        clock = patch.object(providers.time, "time", return_value=NOW)
        self.now = clock.start()
        self.addCleanup(clock.stop)
        https = patch.object(providers, "HTTPSConnection")
        self.https = https.start()
        self.addCleanup(https.stop)
        self.connection = self.https.return_value

    def response(self, data, status=200):
        reply = BytesIO(json.dumps({"data": data, "other": "private"}).encode())
        reply.status = status
        self.connection.getresponse.return_value = reply

    def test_no_keys_no_connections(self):
        os.environ.update(OPENROUTER_API_KEY="unused", ZAI_API_KEY="unused")
        for provider in ("openrouter", "zai", "claude"):
            self.assertFalse(providers.read(provider, refresh=True)["available"])
        os.environ["QUOTAGLOW_ZAI_API_KEY"] = "private\nheader"
        self.assertFalse(providers.read("zai")["available"])
        self.https.assert_not_called()
        self.assertFalse(self.cache.exists())

    def test_claude_minimizes_statusline_data(self):
        event = {
            "workspace": {"cwd": "private"},
            "session_id": "private",
            "rate_limits": {
                "five_hour": {"used_percentage": 28.5, "resets_at": NOW + 5520},
                "seven_day": {"used_percentage": 99.8},
                "spend_limit": {"used_percentage": 100, "used_usd": 12345},
                "private": {"used_percentage": 50},
            },
        }
        result = providers.ingest_claude(StringIO(json.dumps(event)))
        self.assertTrue(result["blocked"])
        self.assertEqual(
            result["windows"],
            [
                {"label": "5h", "remaining": 72, "reset": "1h 32m"},
                {"label": "7d", "remaining": 1, "reset": ""},
                {"label": "Spend", "remaining": 0, "reset": ""},
            ],
        )
        path = self.cache / "claude.json"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.cache.stat().st_mode & 0o777, 0o700)
        self.assertEqual(
            json.loads(path.read_text()),
            {
                "checked": NOW,
                "state": "ok",
                "windows": {"5h": [72, NOW + 5520], "7d": [1, 0], "Spend": [0, 0]},
            },
        )
        self.assertEqual(providers.read("claude"), result)
        self.now.return_value = NOW + 900
        stale = providers.read("claude", refresh=True)
        self.assertTrue(stale["stale"])
        self.assertEqual(stale["windows"][0]["reset"], "1h 17m")
        self.https.assert_not_called()

    def test_claude_partial_input_and_reset(self):
        event = {
            "rate_limits": {"seven_day": {"used_percentage": 0, "resets_at": NOW + 60}}
        }
        result = providers.ingest_claude(BytesIO(json.dumps(event).encode()))
        self.assertEqual(
            result["windows"], [{"label": "7d", "remaining": 100, "reset": "1m"}]
        )
        for invalid in (
            "{}",
            "[]",
            "{",
            '{"rate_limits":{"five_hour":{"used_percentage":true}}}',
            '{"rate_limits":{"spend_limit":{"used_percentage":NaN}}}',
            "x" * (1024 * 1024 + 1),
        ):
            self.assertFalse(providers.ingest_claude(StringIO(invalid))["available"])
        self.assertEqual(providers.read("claude"), result)
        self.now.return_value += 60
        self.assertTrue(providers.read("claude")["stale"])

    def test_openrouter_cap_and_cache(self):
        os.environ["QUOTAGLOW_OPENROUTER_API_KEY"] = "private"
        self.response(
            {
                "limit": 50,
                "limit_remaining": 36,
                "limit_reset": "monthly",
                "label": "private",
                "usage": 12345,
            }
        )
        result = providers.read("openrouter")
        self.assertEqual(
            result["windows"], [{"label": "Key", "remaining": 72, "reset": "1h 32m"}]
        )
        self.https.assert_called_once_with("openrouter.ai", timeout=4)
        self.connection.request.assert_called_once_with(
            "GET",
            "/api/v1/key",
            headers={
                "Authorization": "Bearer private",
                "Accept": "application/json",
            },
        )
        self.assertFalse(result["stale"])
        self.assertNotIn("private", str(result))
        self.now.return_value += 60
        self.assertEqual(providers.read("openrouter")["windows"][0]["reset"], "1h 31m")
        self.https.assert_called_once()
        (path,) = self.cache.iterdir()
        self.assertNotIn("private", path.name + path.read_text())
        self.assertNotIn("12345", path.read_text())
        self.response({"limit": 1, "limit_remaining": -1, "limit_reset": "weekly"})
        refreshed = providers.read("openrouter", refresh=True)
        self.assertTrue(refreshed["blocked"])
        self.assertEqual(refreshed["windows"][0]["reset"], "4d 1h")
        self.assertEqual(self.https.call_count, 2)

    def test_unset_cap_and_zero_cap(self):
        os.environ["QUOTAGLOW_OPENROUTER_API_KEY"] = "private"
        self.response({"limit": None, "limit_remaining": None})
        result = providers.read("openrouter")
        self.assertFalse(result["available"])
        self.assertIn("No spending cap", result["note"])
        self.assertEqual(result, providers.read("openrouter"))
        self.https.assert_called_once()
        self.response({"limit": 0, "limit_remaining": 0})
        self.assertTrue(providers.read("openrouter", refresh=True)["blocked"])

    def test_fractional_cap(self):
        os.environ["QUOTAGLOW_OPENROUTER_API_KEY"] = "private"
        for cap, left, expected in ((0.69, 0.69, 100), (1, 0.07, 7), (1, 0.001, 1)):
            self.response(
                {"limit": cap, "limit_remaining": left, "limit_reset": "daily"}
            )
            result = providers.read("openrouter", refresh=True)
            self.assertEqual(result["windows"][0]["remaining"], expected)
            self.assertEqual(result["windows"][0]["reset"], "1h 32m")

    def test_zai_known_windows_only(self):
        os.environ["QUOTAGLOW_ZAI_API_KEY"] = "private"
        self.response(
            {
                "limits": [
                    {"type": "TIME_LIMIT", "unit": 5, "number": 1, "percentage": 70},
                    {"type": "TOKENS_LIMIT", "unit": 6, "number": 1, "percentage": 2},
                    {
                        "type": "TOKENS_LIMIT",
                        "unit": 3,
                        "number": 5,
                        "percentage": 10,
                        "nextResetTime": (NOW + 300) * 1000,
                    },
                    {"type": "private", "unit": 3, "number": 5, "percentage": 100},
                ]
            }
        )
        result = providers.read("zai")
        self.https.assert_called_once_with("api.z.ai", timeout=4)
        self.connection.request.assert_called_once_with(
            "GET",
            "/api/monitor/usage/quota/limit",
            headers={"Authorization": "private", "Accept": "application/json"},
        )
        self.assertEqual(
            result["windows"],
            [
                {"label": "5h", "remaining": 90, "reset": "5m"},
                {"label": "7d", "remaining": 98, "reset": ""},
                {"label": "MCP", "remaining": 30, "reset": ""},
            ],
        )
        self.assertFalse(result["blocked"])

    def test_failed_refresh_retains_stale_only_for_same_key(self):
        os.environ["QUOTAGLOW_OPENROUTER_API_KEY"] = "first"
        self.response({"limit": 50, "limit_remaining": 42})
        good = providers.read("openrouter")
        self.now.return_value += 120
        self.connection.request.side_effect = TimeoutError("private")
        result = providers.read("openrouter")
        self.assertEqual(result["windows"], good["windows"])
        self.assertTrue(result["stale"])
        self.assertNotIn("private", str(result))
        self.assertEqual(providers.read("openrouter"), result)
        self.assertEqual(self.https.call_count, 2)
        os.environ["QUOTAGLOW_OPENROUTER_API_KEY"] = "second"
        self.assertFalse(providers.read("openrouter")["available"])
        self.assertEqual(self.https.call_count, 3)
        self.assertTrue(
            all("private" not in path.read_text() for path in self.cache.iterdir())
        )

    def test_redirect_and_malformed_payload(self):
        os.environ["QUOTAGLOW_ZAI_API_KEY"] = "private"
        self.response({"limits": []}, status=302)
        self.assertFalse(providers.read("zai")["available"])
        self.connection.request.assert_called_once()
        self.connection.close.assert_called_once()
        for data in ([], {}, {"limits": None}, {"limits": [None, {}]}):
            self.response(data)
            self.assertFalse(providers.read("zai", refresh=True)["available"])

    def test_untrusted_cache(self):
        self.cache.mkdir()
        path = self.cache / "claude.json"
        for content in (
            "{",
            '{"state":"private","checked":0,"windows":{}}',
            '{"state":"ok","checked":0,"windows":{"private":[40,0]}}',
        ):
            path.write_text(content)
            result = providers.read("claude")
            self.assertFalse(result["available"])
            self.assertNotIn("private", str(result))

    def test_cache_path_and_storage_failure(self):
        with self.assertRaises(ValueError):
            providers._cache_path("../invalid")
        self.cache.write_text("private")
        event = {"rate_limits": {"five_hour": {"used_percentage": 28}}}
        result = providers.ingest_claude(StringIO(json.dumps(event)))
        self.assertFalse(result["available"])
        self.assertNotIn(str(self.cache), str(result))
        self.assertEqual(self.cache.read_text(), "private")
