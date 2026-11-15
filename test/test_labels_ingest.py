import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/notebooks'))
from helpers.codebook_ingest import parse_teds_pages, parse_file, prepare_directory, bronze_record


class LabelTests(unittest.TestCase):
    def test_wrapped_labels_and_continuation_pages(self):
        rows = parse_teds_pages([
            'LOS: Length of stay\nValue Label Frequency %\n1 One day 4 40%\n',
            'LOS: Length of stay\nValue Label Frequency %\n2 Longer than\none day\n6 60%\nTotal 10 100%'])
        self.assertEqual([(r['code'], r['label'], r['pdf_page']) for r in rows],
                         [('1', 'One day', 1), ('2', 'Longer than one day', 2)])

    def test_reject_incomplete_or_unreconciled_tables(self):
        for text in [
            'V: Variable\nValue Label Frequency %\n1 Yes 4 40%\nTotal 10 100%',
            'V: Variable\nValue Label Frequency %\n1 Yes',
            'V: Variable\nValue Label Frequency %\n1 Yes 4 40%',
            'No extracted text',
            'V: Variable\nValue Label Frequency %\n1 Yes 4 40%\n1 No 6 60%\nTotal 10 100%']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_teds_pages([text])

    def test_extension_routing_csv_and_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'labels.CSV'
            path.write_text('variable,code,label\nPSOURCE,7,"Court, criminal justice"\n')
            parsed = parse_file(path)
            self.assertEqual(parsed['rows'][0]['label'], 'Court, criminal justice')
            self.assertEqual(len(prepare_directory(directory, {'PSOURCE'})), 1)
            (Path(directory) / 'copy.csv').write_bytes(path.read_bytes())
            self.assertEqual(len(prepare_directory(directory, {'PSOURCE'})), 1)
            (Path(directory) / 'copy.csv').write_text('variable,code,label\nPSOURCE,7,Other\n')
            with self.assertRaises(ValueError): prepare_directory(directory, {'PSOURCE'})
            with self.assertRaises(ValueError): prepare_directory(directory, {'AGE'})

    def test_bronze_preserves_text_and_nulls_for_silver_conversion(self):
        row = dict(variable='PSOURCE', code='007', label='Court', pdf_page=41,
                   frequency=278988, file_size_bytes=100, parser_method='pdf-v1')
        self.assertEqual(bronze_record(row), ('PSOURCE', '007', 'Court', '41', '278988', '100', 'pdf-v1'))
        row.update(pdf_page=None, frequency=None)
        self.assertEqual(bronze_record(row)[3:5], (None, None))

    def test_bronze_silver_contract_and_dependency(self):
        import re
        import yaml
        from helpers.silver_ingest import validate_contract
        root = Path(__file__).resolve().parents[1]
        ddl = (root / 'src/sql/ddl/table/mappings/teds_d_labels.sql').read_text()
        contracts = []
        for layer in ('bronze', 'silver'):
            body = ddl.split(":" + layer + "_schema || '.teds_d_labels') (", 1)[1].split(')', 1)[0]
            contracts.append(dict((name, kind.lower()) for name, kind in
                                  re.findall(r'`(\w+)` (STRING|INT|BIGINT|TIMESTAMP)', body)))
        self.assertEqual(validate_contract(*contracts, ['variable', 'code'])[:3], ['variable', 'code', 'label'])
        job = yaml.safe_load((root / 'resources/teds/ingest_teds.job.yml').read_text())['resources']['jobs']['ingest_teds_d']
        tasks = {task['task_key']: task for task in job['tasks']}
        acquire = tasks['acquire_teds_d_source']
        raw_bronze = tasks['ingest_teds_d_bronze']
        bronze = tasks['ingest_teds_d_labels_bronze']
        raw_silver = tasks['ingest_teds_d_silver']
        silver = tasks['ingest_teds_d_labels_silver']
        self.assertEqual(raw_bronze['depends_on'], [{'task_key': acquire['task_key']}])
        self.assertEqual(bronze['depends_on'], [{'task_key': raw_bronze['task_key']}])
        self.assertEqual(raw_silver['depends_on'], [{'task_key': silver['task_key']}])
        self.assertEqual(silver['depends_on'], [{'task_key': bronze['task_key']}])
        config = silver['notebook_task']['base_parameters']
        self.assertEqual(config['unique_per_release'], 'true')
        sql = (root / config['sql_file']).read_text()
        for name, kind in contracts[1].items():
            if kind in ('int', 'bigint'):
                self.assertIn(f"TRY_CAST(NULLIF(TRIM(`{name}`), '') AS {kind.upper()})", sql)
        self.assertIn(bronze['task_key'] + '.values.batch_id', config['batch_id'])

    def test_invalid_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'labels.csv'
            for text in ['variable,code,label\nV,1,Yes\nV,1,No\n',
                         'variable,code,label\nV,1,\n',
                         'variable,code,label\nV,1,Yes,extra\n',
                         'code,label\n1,Yes\n']:
                path.write_text(text)
                with self.assertRaises(ValueError): parse_file(path)
            path = Path(directory) / 'notes.txt'
            path.write_text('notes')
            with self.assertRaises(ValueError): parse_file(path)


if __name__ == '__main__': unittest.main()
