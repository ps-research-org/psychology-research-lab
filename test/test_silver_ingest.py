import re
import sys
import tempfile
import unittest
from pathlib import Path
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src/notebooks"))
from helpers.silver_ingest import validate_contract, task_file, METADATA_COLUMNS


def schemas():
    meta={name:("timestamp" if name=="_ingested_at" else "string") for name in METADATA_COLUMNS}
    return ({"id":"string","score":"string",**meta}, {"id":"bigint","score":"int",**meta})

class SilverTests(unittest.TestCase):
    def test_valid_typed_contract(self):
        source,target=schemas()
        self.assertEqual(validate_contract(source,target,["id"]),["id","score"])

    def test_reject_schema_drift_and_types(self):
        for mode in ["order","numeric_bronze","provenance","unsupported","bad_key"]:
            source,target=schemas();keys=["id"]
            if mode=="order":source={"score":"string","id":"string",**{k:v for k,v in source.items() if k.startswith("_")}}
            if mode=="numeric_bronze":source["score"]="int"
            if mode=="provenance":target["_ingested_at"]="string"
            if mode=="unsupported":target["score"]="array<int>"
            if mode=="bad_key":keys=["missing"]
            with self.subTest(mode=mode),self.assertRaises(ValueError):validate_contract(source,target,keys)

    def test_sql_path_is_confined(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"src/sql/tasks/valid.sql";path.parent.mkdir(parents=True);path.write_text("SELECT 1")
            self.assertEqual(task_file(d,"src/sql/tasks/valid.sql"),path.resolve())
            for relative in ["/tmp/evil.sql","src/sql/tasks/../evil.sql","src/sql/ddl/evil.sql","src/sql/tasks/missing.sql"]:
                with self.assertRaises(ValueError):task_file(d,relative)

    def test_teds_sql_covers_destination_and_dependency(self):
        root=Path(__file__).resolve().parents[1]
        ddl=(root/"src/sql/ddl/table/teds_d.sql").read_text().split("'.silver_teds_d'",1)[1]
        fields=re.findall(r'^  `([^`]+)` (INT|BIGINT|STRING|TIMESTAMP)',ddl,re.M)
        sql=(root/"src/sql/tasks/ingest_teds_d_silver.sql").read_text()
        projection=re.findall(r'AS `(\w+)`',sql)
        self.assertEqual(projection,[name for name,kind in fields if not name.startswith("_")])
        for name,kind in fields:
            if not name.startswith("_"):
                self.assertIn(f"TRY_CAST(NULLIF(TRIM(`{name}`), '') AS {kind})",sql)
        job=yaml.safe_load((root/"resources/ingest_teds.job.yml").read_text())["resources"]["jobs"]["ingest_teds_bronze"]
        tasks={t["task_key"]:t for t in job["tasks"]}
        self.assertEqual(tasks["ingest_teds_d_silver"]["depends_on"],[{"task_key":"ingest_teds_d_bronze"}])
        self.assertEqual({p["name"] for p in job["parameters"]},
                         {"source_path","source_release","source_retrieved_at"})
        settings=tasks["ingest_teds_d_silver"]["notebook_task"]["base_parameters"]
        self.assertEqual(settings["source_sha256"],"{{tasks.ingest_teds_d_bronze.values.source_sha256}}")
        self.assertEqual(settings["source_row_count"],"{{tasks.ingest_teds_d_bronze.values.source_row_count}}")

if __name__ == "__main__":unittest.main()
