"""The quota history module is shared by all three readers."""

import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

from quotaglow import history


class QuotaHistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name)
        self.now = int(time.time())
        self.end = self.now + 86400

    def sample(
        self, when, weekly, short=None, reset=None, tier="pro", source="native", pool="codex"
    ):
        windows = [
            {"used": weekly, "minutes": 10080, "reset_at": self.end if reset is None else reset}
        ]
        if short is not None:
            windows.append({"used": short, "minutes": 300, "reset_at": self.now + 3600})
        data = {
            "sampled_at": when,
            "plan": tier,
            "source": source,
            "buckets": [{"id": pool, "title": pool, "windows": windows}],
        }
        history.record(self.cache, data)
        return data

    def plots(self, data):
        result = {"usage_plan": {"bucket_id": data["buckets"][0]["id"]}, "buckets": data["buckets"]}
        return history.charts(self.cache, data, result, self.now)[0]["charts"]

    def values(self, chart):
        return [point["value"] for point in chart["bins"] if point]

    def test_five_hour_change_excludes_old_usage_and_keeps_blank_gaps(self):
        self.sample(self.now - 18001, 4)
        self.sample(self.now - 18000, 20)
        short, week = self.plots(self.sample(self.now, 23.5))
        self.assertEqual(self.values(short), [0, 3.5])
        self.assertFalse(short["bins"][30])
        self.assertEqual(short["metric"], "3.5% of weekly quota")
        self.assertTrue(week["native"])
        self.assertEqual(week["bins"][-1]["value"], 23.5)

    def test_real_short_window_uses_its_own_reset_and_scale(self):
        self.sample(self.now - 14401, 20, 93)
        self.sample(self.now - 14400, 20, 4)
        short, week = self.plots(self.sample(self.now, 23, 28))
        self.assertEqual(self.values(short), [4, 28])
        self.assertEqual(short["metric"], "28% used")
        self.assertEqual(week["metric"], "23% used")

    def test_reset_crossing_sums_observed_changes_without_refill_spike(self):
        self.end = self.now + history.WEEK - 3600
        self.sample(self.now - 15000, 95, reset=self.now - 3600)
        self.sample(self.now - 3900, 99, reset=self.now - 3600)
        short, week = self.plots(self.sample(self.now, 2))
        self.assertEqual(self.values(short), [0, 4, 6])
        self.assertEqual(self.values(week), [2])

    def test_idle_weekly_quota_counts_first_use_in_rolling_view(self):
        self.end = self.now + history.WEEK - 3600
        self.sample(self.now - 7200, 0, reset=0)
        self.sample(self.now - 3600, 7)
        short, week = self.plots(self.sample(self.now, 9))
        self.assertEqual(self.values(short), [0, 7, 9])
        self.assertEqual(self.values(week), [7, 9])

    def test_rounded_reset_clock_keeps_both_graphs_continuous(self):
        self.end = self.now + 6 * 86400
        self.sample(self.now - 14400, 10, reset=self.end - 1)
        self.sample(self.now - 7200, 14, reset=self.end + 1)
        short, week = self.plots(self.sample(self.now, 19))
        self.assertEqual(self.values(short), [0, 4, 9])
        self.assertEqual(self.values(week), [10, 14, 19])

    def test_early_reset_excludes_the_previous_week(self):
        self.sample(self.now - 7200, 80, reset=self.end - 86400)
        short, week = self.plots(self.sample(self.now, 2))
        self.assertEqual(self.values(week), [2])
        self.assertNotIn(80, self.values(short))

    def test_other_pools_tiers_and_stale_fallbacks_are_isolated(self):
        self.sample(self.now - 10800, 61, tier="plus")
        self.sample(self.now - 7200, 25, pool="3p")
        self.sample(self.now - 3600, 3, source="session")
        short, week = self.plots(self.sample(self.now, 46))
        self.assertEqual(self.values(week), [46])
        self.assertEqual(short["metric"], "Collecting changes")

    def test_stale_does_not_extend_series_and_due_waits_for_provider(self):
        short, week = self.plots(self.sample(self.now - 14400, 21))
        self.assertFalse(week["bins"][-1])
        self.assertFalse(short["bins"][-1])
        _, due = self.plots(self.sample(self.now - 150, 99, reset=self.now - 30))
        self.assertIn("Reset due", due["message"])

    def test_short_and_weekly_quotas_remain_separate_for_partner_models(self):
        main = self.sample(self.now, 5, 2, pool="gemini")
        partner = self.sample(self.now, 52, 0, pool="3p")
        partner["buckets"][0]["windows"][1]["reset_at"] = None
        main["buckets"].extend(partner["buckets"])
        result = {"usage_plan": {"bucket_id": "gemini"}, "buckets": main["buckets"]}
        groups = history.charts(self.cache, main, result, self.now)
        self.assertEqual(groups[1]["charts"][0]["message"], "Starts on first use")
        self.assertEqual(self.values(groups[1]["charts"][1]), [52])
        self.assertEqual(self.values(groups[0]["charts"][1]), [5])

    def test_readings_are_private_deduplicated_and_pruned(self):
        self.sample(self.now - 9 * 86400, 65)
        self.sample(self.now, 21)
        self.sample(self.now, 22)
        path = self.cache / history.DATABASE
        self.assertEqual(path.stat().st_mode & 0o077, 0)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("SELECT used FROM samples").fetchall(), [(22,)])

    def test_missing_history_still_displays_current_percentage(self):
        (self.cache / history.DATABASE).write_text("invalid")
        short, week = self.plots(self.sample(self.now, 21))
        self.assertEqual(self.values(week), [21])
        self.assertEqual(short["metric"], "Collecting changes")
