"""Unit tests for scripts/check_data_hygiene.py."""

import unittest
import os
import sys

# Add scripts directory to sys.path
HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

from check_data_hygiene import find_violations, normalize_path


class TestCheckDataHygiene(unittest.TestCase):

    def test_normalize_path(self):
        self.assertEqual(normalize_path(r"data\ea.txt"), "data/ea.txt")
        self.assertEqual(normalize_path("./data/ea.txt"), "data/ea.txt")
        self.assertEqual(normalize_path("/data/ea.txt"), "data/ea.txt")

    def test_clean_files_pass(self):
        clean_files = [
            "DATA_POLICY.md",
            "ROADMAP.md",
            "data/README.md",
            "data/prospect_countries.txt",
            "tool/gui/server.py",
            "tool/gui/model.py",
            "tool/lineup.py",
            "tool/nhlapi.py",
            "scripts/check_data_hygiene.py",
        ]
        violations = find_violations(clean_files)
        self.assertEqual(violations, [], f"Unexpected violations for clean files: {violations}")

    def test_ea_dumps_detected(self):
        ea_files = [
            "data/ea.txt",
            "data/ea300.txt",
            "data/ea_attr_extra.txt",
            "data/decode_round2.json",
        ]
        violations = find_violations(ea_files)
        violated_paths = [v[0] for v in violations]
        self.assertEqual(sorted(violated_paths), sorted(ea_files))

    def test_scraped_datasets_detected(self):
        scraped_files = [
            "data/ahl_rosters.txt",
            "data/dfo_lines.py",
            "data/nhlratings.txt",
            "data/ovr_manual.txt",
        ]
        violations = find_violations(scraped_files)
        violated_paths = [v[0] for v in violations]
        self.assertEqual(sorted(violated_paths), sorted(scraped_files))

    def test_saves_backups_and_portraits_detected(self):
        prohibited = [
            "RosterCustom4",
            "user/portrait_override/56000.dds",
            "savedata/param.sfo",
            "RosterBackups/backup.zip",
            "tool/lineup.py.bak_exact",
            "roster.db",
        ]
        violations = find_violations(prohibited)
        violated_paths = [v[0] for v in violations]
        self.assertEqual(sorted(violated_paths), sorted(prohibited))

    def test_caches_and_logs_detected(self):
        cache_files = [
            "data/api32.txt",
            "data/api32.txt.prev",
            "data/api32.txt.new",
            "data/api32_hands.json",
            "data/api9.txt",
            "data/bio.txt",
            "data/draft_picks.txt",
            "data/mtl.txt",
            "data/prospects.txt",
            "data/prospects_report.txt",
            "data/dfo_cache.json",
            "data/teamsel_log.txt",
        ]
        violations = find_violations(cache_files)
        violated_paths = [v[0] for v in violations]
        self.assertEqual(sorted(violated_paths), sorted(cache_files))


if __name__ == "__main__":
    unittest.main()
