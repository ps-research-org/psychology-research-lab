import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/notebooks"))
import json
import yaml
from helpers.bronze_ingest import inspect_csv, validate_location, retrieval_time, NULL_SENTINEL
job = yaml.safe_load((Path(__file__).resolve().parents[1] / "resources/teds/ingest_teds.job.yml").read_text())
tasks = job["resources"]["jobs"]["ingest_teds_d"]["tasks"]
RAW_BRONZE = next(task for task in tasks if task["task_key"] == "ingest_teds_d_bronze")
SOURCE_COLUMNS = json.loads(RAW_BRONZE["notebook_task"]["base_parameters"]["expected_source_columns"])

class SourceInspectionTests(unittest.TestCase):
    def write(self, directory, header=None, rows=None):
        path=Path(directory)/"fixture.csv"
        with path.open("w",newline="",encoding="utf-8") as f:
            writer=csv.writer(f)
            writer.writerow(SOURCE_COLUMNS if header is None else header)
            writer.writerows([["-9"]*76] if rows is None else rows)
        return path

    def test_quoted_text_and_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            values=["-9"]*76
            values[0]="2024";values[1]="000001";values[2]='text, with "quotes" and\nnewline'
            path=self.write(d,rows=[values])
            info=inspect_csv(path,expected_rows=1)
            self.assertEqual(info["sha256"],hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(info["file_size_bytes"],path.stat().st_size)

    def test_checksum_and_count_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.write(d)
            with self.assertRaisesRegex(ValueError,"checksum"):inspect_csv(path,"0"*64)
            with self.assertRaisesRegex(ValueError,"Expected"):inspect_csv(path,expected_rows=2)

    def test_header_order_and_width(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.write(d,header=list(reversed(SOURCE_COLUMNS)))
            with self.assertRaisesRegex(ValueError,"header"):inspect_csv(path, expected_source_columns=SOURCE_COLUMNS)
            path=self.write(d,rows=[["x"]*75])
            with self.assertRaisesRegex(ValueError,"field count"):inspect_csv(path)

    def test_empty_and_reserved_null(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.write(d,rows=[])
            with self.assertRaisesRegex(ValueError,"Empty"):inspect_csv(path)
            path=self.write(d,rows=[[NULL_SENTINEL]*76])
            with self.assertRaisesRegex(ValueError,"null marker"):inspect_csv(path)

    def test_malformed_quoting(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.write(d)
            with path.open("a") as f:f.write('"unclosed')
            with self.assertRaises(csv.Error):inspect_csv(path)

    def test_environment_path_boundary(self):
        validate_location("/Volumes/workspace/psychology_lab_dev/landing/file.csv","workspace","psychology_lab_dev")
        for path in ["/Volumes/workspace/psychology_lab_prod/landing/file.csv",
                     "/Volumes/workspace/psychology_lab_dev/landing/../file.csv",
                     "/Volumes/workspace/psychology_lab_dev/landing/*.csv"]:
            with self.assertRaises(ValueError):validate_location(path,"workspace","psychology_lab_dev")

    def test_retrieval_time_requires_timezone(self):
        self.assertIsNone(retrieval_time(""))
        self.assertEqual(retrieval_time("2026-11-14T10:00:00-05:00").hour,15)
        with self.assertRaises(ValueError):retrieval_time("2026-11-14T10:00:00")

if __name__ == "__main__":unittest.main()
