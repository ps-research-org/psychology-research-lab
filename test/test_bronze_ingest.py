import csv
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/notebooks"))
from helpers.bronze_ingest import column_mapping, inspect_csv, publish_task_values, METADATA_COLUMNS

class GenericBronzeTests(unittest.TestCase):
    def test_publish_measurements_on_load_and_skip(self):
        from unittest.mock import MagicMock
        for status in ["loaded","skipped_already_loaded"]:
            dbutils=MagicMock()
            publish_task_values(dbutils,{"sha256":"a"*64,"source_row_count":12,"status":status},"release-v1")
            values={call.kwargs["key"]:call.kwargs["value"] for call in dbutils.jobs.taskValues.set.call_args_list}
            self.assertEqual(values,{"source_sha256":"a"*64,"source_row_count":12,"source_release":"release-v1","bronze_status":status})

    def test_maps_by_position_with_different_names(self):
        self.assertEqual(column_mapping(["csv_B","csv_A"], ["first","second"]+METADATA_COLUMNS,["first"]),
                         [("csv_B","first"),("csv_A","second")])

    def test_column_count_mismatch(self):
        with self.assertRaisesRegex(ValueError,"counts"):
            column_mapping(["a","b"],["first"]+METADATA_COLUMNS,["first"])

    def test_metadata_must_be_last_in_order(self):
        with self.assertRaisesRegex(ValueError,"provenance"):
            column_mapping(["a"],["first"]+list(reversed(METADATA_COLUMNS)),["first"])

    def test_invalid_or_duplicate_headers_and_keys(self):
        for header, columns, keys in [
            (["a","A"],["first","second"]+METADATA_COLUMNS,["first"]),
            ([" "],["first"]+METADATA_COLUMNS,["first"]),
            (["a"],["first"]+METADATA_COLUMNS,["missing"]),
            (["a"],["first"]+METADATA_COLUMNS,[]),
            (["a"],["first"]+METADATA_COLUMNS,["first","first"]),
            (["a"],["unsafe;name"]+METADATA_COLUMNS,["unsafe;name"]),
        ]:
            with self.subTest(header=header,keys=keys), self.assertRaises(ValueError):
                column_mapping(header,columns,keys)

    def test_non_teds_csv_without_expected_header(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"example.csv"
            with path.open("w",newline="") as f:
                writer=csv.writer(f);writer.writerow(["participant","score"]);writer.writerow(["001","not-yet-numeric"])
            info=inspect_csv(path,expected_rows=1)
            self.assertEqual(info["source_columns"],["participant","score"])
            self.assertEqual(info["source_row_count"],1)
            with self.assertRaisesRegex(ValueError,"header"):
                inspect_csv(path,expected_source_columns=["score","participant"])

    def test_duplicate_csv_headers_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"example.csv";path.write_text("id,ID\n1,2\n")
            with self.assertRaisesRegex(ValueError,"duplicate"):
                inspect_csv(path)

if __name__ == "__main__": unittest.main()
