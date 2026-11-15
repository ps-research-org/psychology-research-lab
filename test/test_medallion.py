"""Namespace routing regressions for same-named Bronze and Silver objects."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace, ModuleType
from unittest.mock import MagicMock, patch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/notebooks'))
from helpers.ddl_deploy import plan, apply
from helpers.silver_ingest import ingest_batch_to_silver


class MedallionTests(unittest.TestCase):
    def test_production_objects_and_dev_isolation(self):
        bundle = yaml.safe_load((ROOT / 'databricks.yml').read_text())
        for layer in ('bronze', 'silver', 'gold'):
            self.assertEqual(bundle['targets']['prod']['variables'][layer + '_schema'], layer)
            self.assertEqual(bundle['targets']['dev']['variables'][layer + '_schema'], layer + '_dev')
        objects = {(e['schema_parameter'], e['name']) for e in plan(ROOT)}
        for layer in ('bronze', 'silver'):
            self.assertIn((layer + '_schema', 'teds_d'), objects)
            self.assertIn((layer + '_schema', 'teds_d_labels'), objects)
        self.assertIn(('gold_schema', 'teds_d_substance_profile'), objects)
        self.assertIn(('silver_schema', 'teds_d_labeled'), objects)

    def test_job_tasks_route_to_their_layers(self):
        job = yaml.safe_load((ROOT / 'resources/teds/ingest_teds.job.yml').read_text())['resources']['jobs']['ingest_teds_d']
        tasks = {task['task_key']: task for task in job['tasks']}
        acquisition = tasks['acquire_teds_d_source']['notebook_task']['base_parameters']
        self.assertEqual(acquisition['catalog'], '${var.catalog}')
        self.assertEqual(acquisition['bronze_schema'], '${var.bronze_schema}')
        for task in job['tasks']:
            if task['task_key'] == 'acquire_teds_d_source':
                continue
            params = task['notebook_task']['base_parameters']
            layer = 'silver' if task['task_key'].endswith('_silver') else 'bronze'
            self.assertEqual(params['schema'], '${var.' + layer + '_schema}')
            if layer == 'silver':
                self.assertEqual(params['source_schema'], '${var.bronze_schema}')
                self.assertEqual(params['source_table'], params['target_table'])
            if task['task_key'] == 'ingest_teds_d_labels_bronze':
                self.assertEqual(params['silver_schema'], '${var.silver_schema}')

    def test_missing_or_colliding_bindings_fail_before_spark(self):
        spark = MagicMock()
        for bindings in ({}, {'bronze_schema': 'same', 'silver_schema': 'same', 'gold_schema': 'gold'}):
            with self.assertRaises(ValueError):
                apply(spark, ROOT, 'workspace', 'bronze', 'test', schemas=bindings)
        spark.sql.assert_not_called()

    def test_same_named_objects_have_independent_receipts_and_retries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'src/sql/ddl/table/combined.sql'
            path.parent.mkdir(parents=True)
            path.write_text('\n'.join(
                f"CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :{layer}_schema || '.teds_d') (id STRING) USING DELTA;"
                for layer in ('bronze', 'silver')))
            receipts, created = [], set()
            spark = MagicMock()
            spark.catalog.tableExists.side_effect = lambda name: name in created
            def execute(sql, args=None):
                result = MagicMock()
                result.collect.return_value = receipts[:] if sql.startswith('SELECT file_path') else []
                if sql.startswith('CREATE TABLE IF NOT EXISTS IDENTIFIER'):
                    layer = 'bronze' if ':bronze_schema' in sql else 'silver'
                    created.add(f"workspace.{args[layer + '_schema']}.teds_d")
                if sql.startswith('INSERT INTO'):
                    receipts.append(SimpleNamespace(file_path=args['path'], file_sha256=args['checksum'],
                                                    object_kind=args['kind'], object_name=args['name']))
                return result
            spark.sql.side_effect = execute
            bindings = {layer + '_schema': layer for layer in ('bronze', 'silver', 'gold')}
            first = apply(spark, directory, 'workspace', 'bronze', 'test', schemas=bindings)
            self.assertEqual([e['status'] for e in first], ['created', 'created'])
            self.assertEqual({r.object_name for r in receipts}, {'bronze.teds_d', 'silver.teds_d'})
            second = apply(spark, directory, 'workspace', 'bronze', 'test', schemas=bindings)
            self.assertEqual([e['status'] for e in second], ['skipped_applied', 'skipped_applied'])
            self.assertEqual(created, {'workspace.bronze.teds_d', 'workspace.silver.teds_d'})

    def test_batch_reads_bronze_receipts_and_passes_source_schema(self):
        # Only receipt routing is mocked; the conversion/quality contract has separate tests.
        functions = ModuleType('pyspark.sql.functions')
        functions.col = MagicMock(return_value=MagicMock())
        sql_module = ModuleType('pyspark.sql')
        sql_module.functions = functions
        spark = MagicMock()
        spark.table.return_value.where.return_value.orderBy.return_value.collect.return_value = [
            SimpleNamespace(source_sha256='a' * 64, source_release='release', source_row_count=2)]
        with patch.dict(sys.modules, {'pyspark': ModuleType('pyspark'), 'pyspark.sql': sql_module,
                                     'pyspark.sql.functions': functions}), \
             patch('helpers.silver_ingest.ingest_to_silver') as ingest:
            ingest.return_value = {'source_row_count': 2, 'silver_row_count': 2, 'rows_added': 0}
            result = ingest_batch_to_silver(spark, '.', 'workspace', 'silver', 'teds_d', 'teds_d',
                                          'src/sql/tasks/teds/ingest_teds_d_silver.sql', 'ingestion_batches',
                                          'b' * 64, 'release', ['CASEID'], source_schema='bronze')
        spark.table.assert_called_once_with('workspace.bronze.ingestion_batches')
        self.assertEqual(ingest.call_args.kwargs['source_schema'], 'bronze')
        self.assertEqual(ingest.call_args.args[3:6], ('silver', 'teds_d', 'teds_d'))
        self.assertEqual(result['rows_added'], 0)


if __name__ == '__main__':
    unittest.main()
