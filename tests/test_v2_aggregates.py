"""Integrity and publication-boundary checks on the public, aggregate-only v2 assets."""
import csv
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLOTS = ROOT / "paper_plots"
SPEC = importlib.util.spec_from_file_location("v2_aggregates", ROOT / "code/validation/verify_v2_aggregates.py")
aggregates = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(aggregates)


class PublicAggregatesTests(unittest.TestCase):
    def test_complete_release(self):
        self.assertEqual(aggregates.verify(PLOTS), 62)

    def test_changed_counts_are_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            tables = Path(temp) / "tables"
            shutil.copytree(PLOTS / "tables", tables)
            file = tables / "counts.csv"
            with file.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            rows[0]["fp"] = str(int(rows[0]["fp"]) + 1)
            with file.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "confusion counts"):
                aggregates.check_clinical(tables)

    def test_score_bins_cannot_contain_small_outcome_cells(self):
        counts, _ = aggregates.check_clinical(PLOTS / "tables")
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            shutil.copytree(PLOTS / "source_data", work / "source_data")
            file = work / "source_data" / "score_bins.csv"
            with file.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            rows[0]["positive"] = "1"
            with file.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "five examinations"):
                aggregates.check_bins(work, counts)

    def test_public_csv_rejects_unapproved_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "score_bins.csv"
            file.write_text("cohort,method,lower,upper,negative,positive,extra\n")
            with self.assertRaisesRegex(ValueError, "Unexpected fields"):
                aggregates.csv_rows(file, ["cohort", "method", "lower", "upper", "negative", "positive"])

    def test_panel_inventory_excludes_unapproved_files(self):
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "paper_plots"
            shutil.copytree(PLOTS, stage)
            (stage / "unreviewed.csv").write_text("column\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "allowlist"):
                aggregates.check_files(stage)


if __name__ == "__main__":
    unittest.main()
