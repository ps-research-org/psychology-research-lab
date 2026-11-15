import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/notebooks"))
from helpers.ddl_deploy import plan, statements, apply


def ddl(kind="TABLE", name="example"):
    tail = "(value INT) USING DELTA" if kind == "TABLE" else ("AS SELECT 1 AS value" if kind == "VIEW" else "(value INT) RETURNS INT RETURN value")
    return f"CREATE {kind} IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.{name}') {tail};"


class PlanTests(unittest.TestCase):
    def write(self, root, kind, name, sql):
        path = Path(root) / f"src/sql/ddl/{kind}/{name}.sql"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(sql)
        return path

    def test_all_kinds_and_dependency_order(self):
        with tempfile.TemporaryDirectory() as root:
            self.write(root,"view","a", "-- depends-on: src/sql/ddl/udf/z.sql\n" + ddl("VIEW","a"))
            self.write(root,"udf","z", ddl("FUNCTION","z"))
            self.write(root,"table","t", ddl("TABLE","t"))
            entries = plan(root)
            names = [e["name"] for e in entries]
            self.assertEqual(set(names), {"a","z","t"})
            self.assertLess(names.index("z"), names.index("a"))

    def test_multiple_creates_preserve_file_order(self):
        with tempfile.TemporaryDirectory() as root:
            self.write(root,"table","combined",ddl("TABLE","bronze")+"\n"+ddl("TABLE","silver"))
            entries=plan(root)
            self.assertEqual([e["name"] for e in entries],["bronze","silver"])
            self.assertEqual(entries[0]["path"],entries[1]["path"])

    def test_partial_file_retry_applies_remaining_object(self):
        from types import SimpleNamespace
        class Result:
            def __init__(self,rows=()): self.rows=rows
            def collect(self): return self.rows
        class Spark:
            def __init__(self):
                self.catalog=self; self.receipts=[]; self.created=set(); self.fail=True
            def tableExists(self,name): return name.rsplit(".",1)[-1] in self.created
            def sql(self,sql,args=None):
                if sql.startswith("SELECT file_path"): return Result(self.receipts)
                if sql.startswith("CREATE TABLE IF NOT EXISTS IDENTIFIER"):
                    if "'.second'" in sql and self.fail:
                        self.fail=False
                        raise RuntimeError("Simulated second-object failure")
                    self.created.add("first" if "'.first'" in sql else "second")
                if sql.startswith("INSERT INTO"):
                    self.receipts.append(SimpleNamespace(file_path=args["path"],file_sha256=args["checksum"],
                                                        object_kind=args["kind"],object_name=args["name"]))
                return Result()
        with tempfile.TemporaryDirectory() as root:
            self.write(root,"table","combined",ddl("TABLE","first")+"\n"+ddl("TABLE","second"))
            spark=Spark()
            with self.assertRaisesRegex(RuntimeError,"second-object"):
                apply(spark,root,"workspace","dev","abc")
            self.assertEqual(len(spark.receipts),1)
            result=apply(spark,root,"workspace","dev","abc")
            self.assertEqual([r["status"] for r in result],["skipped_applied","created"])
            self.assertEqual(spark.created,{"first","second"})
            self.assertEqual(len(spark.receipts),2)

    def test_unchanged_missing_objects_recreated_with_history_intact(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        for folder, kind in (("table", "TABLE"), ("view", "VIEW"), ("udf", "FUNCTION")):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as root:
                # Same names in different medallion schemas must be checked separately.
                self.write(root, folder, "objects", "\n".join(
                    ddl(kind, "example").replace(":schema", f":{layer}_schema")
                    for layer in ("bronze", "silver")))
                entries = plan(root)
                receipts = [SimpleNamespace(file_path=e["path"], file_sha256=e["sha256"],
                                            object_kind=e["kind"], object_name=f"{layer}.example")
                            for e, layer in zip(entries, ("bronze", "silver"))]
                existing = {"workspace.silver.example"}
                spark = MagicMock()
                spark.catalog.tableExists.side_effect = lambda name: name in existing
                spark.catalog.functionExists.side_effect = lambda name: name in existing
                def execute(sql, args=None):
                    result = MagicMock()
                    result.collect.return_value = receipts[:] if sql.startswith("SELECT file_path") else []
                    if sql.startswith(f"CREATE {kind} IF NOT EXISTS IDENTIFIER"):
                        self.assertIn(":bronze_schema", sql)
                        existing.add("workspace.bronze.example")
                    if sql.startswith("INSERT INTO"):
                        self.assertEqual(args["status"], "recreated_missing")
                        receipts.append(SimpleNamespace(file_path=args["path"], file_sha256=args["checksum"],
                                                        object_kind=args["kind"], object_name=args["name"]))
                    return result
                spark.sql.side_effect = execute
                bindings = {"bronze_schema": "bronze", "silver_schema": "silver"}
                results = apply(spark, root, "workspace", "bronze", "repair", schemas=bindings)
                self.assertEqual([r["status"] for r in results], ["recreated_missing", "skipped_applied"])
                self.assertEqual(len(receipts), 3)  # Prior receipts retained, repair recorded.
                creation_calls = [sql for (sql,), kwargs in spark.sql.call_args_list
                                  if sql.startswith(f"CREATE {kind} IF NOT EXISTS IDENTIFIER")]
                self.assertEqual(len(creation_calls), 1)
                spark.sql.reset_mock()
                results = apply(spark, root, "workspace", "bronze", "retry", schemas=bindings)
                self.assertEqual([r["status"] for r in results], ["skipped_applied", "skipped_applied"])
                self.assertFalse(any(sql.startswith(f"CREATE {kind} IF NOT EXISTS IDENTIFIER")
                                     for (sql,), kwargs in spark.sql.call_args_list))
                self.assertEqual(len(receipts), 3)

    def test_reject_destructive_multi_statement_and_wrong_target(self):
        for sql in [ddl()+"DROP TABLE x;", ddl().replace("CREATE TABLE IF NOT EXISTS","CREATE OR REPLACE TABLE"),
                    ddl().replace(":schema", "'prod'"), "DROP TABLE x;", ddl("VIEW")]:
            with self.subTest(sql=sql), tempfile.TemporaryDirectory() as root:
                self.write(root,"table","bad",sql)
                with self.assertRaises(ValueError): plan(root)

    def test_literals_and_comments_do_not_split_statements(self):
        sql = "-- comment;\n" + ddl().replace("USING DELTA", "USING DELTA COMMENT 'literal; -- text'")
        self.assertEqual(len(statements(sql)),1)
        self.assertEqual(len(statements("CREATE FUNCTION f() RETURNS STRING RETURN $$a;b$$;")),1)

    def test_cycle_and_missing_dependency(self):
        with tempfile.TemporaryDirectory() as root:
            p=self.write(root,"table","a","-- depends-on: missing.sql\n"+ddl())
            with self.assertRaisesRegex(ValueError,"Missing"): plan(root)
            p.write_text("-- depends-on: src/sql/ddl/table/a.sql\n"+ddl())
            with self.assertRaisesRegex(ValueError,"Cyclic"): plan(root)

    def test_duplicate_objects(self):
        with tempfile.TemporaryDirectory() as root:
            self.write(root,"table","a",ddl())
            self.write(root,"view","b",ddl("VIEW"))
            with self.assertRaisesRegex(ValueError,"Duplicate"): plan(root)

    def test_applied_modified_reconciled_and_existing_adopted(self):
        from types import SimpleNamespace
        class Result:
            def __init__(self,rows=()): self.rows=rows
            def collect(self): return self.rows
        class Row:
            file_path="src/sql/ddl/table/old.sql"
            file_sha256="old-hash"
            object_kind="TABLE"
            object_name="old"
        class Catalog:
            def tableExists(self,name): return name.endswith((".old", ".existing"))
            def functionExists(self,name): return False
        class Spark:
            catalog=Catalog()
            def __init__(self): self.calls=[]
            def sql(self,sql,args=None):
                self.calls.append((sql,args))
                if sql.startswith("DESCRIBE TABLE"):
                    return Result([SimpleNamespace(col_name="value", data_type="INT")])
                return Result([Row()] if sql.startswith("SELECT file_path") else [])
        with tempfile.TemporaryDirectory() as root:
            self.write(root,"table","old",ddl("TABLE","old").replace("value INT", "value INT, added STRING"))
            self.write(root,"table","existing",ddl("TABLE","existing"))
            self.write(root,"table","new",ddl("TABLE","new"))
            spark=Spark()
            results=apply(spark,root,"workspace","psychology_lab_dev","abc")
            self.assertTrue(any(sql.startswith("DESCRIBE SCHEMA") for sql,args in spark.calls))
            self.assertFalse(any(sql.startswith("CREATE SCHEMA") for sql,args in spark.calls))
            self.assertEqual({r["status"] for r in results},{"updated","adopted_existing","created"})
            created=[sql for sql,args in spark.calls if sql.startswith("CREATE TABLE IF NOT EXISTS IDENTIFIER")]
            self.assertEqual(len(created),1)
            self.assertIn("'.new'",created[0])
            alterations=[sql for sql,args in spark.calls if sql.startswith("ALTER TABLE")]
            self.assertEqual(len(alterations),1)
            self.assertIn("added STRING",alterations[0])

if __name__ == "__main__": unittest.main()
