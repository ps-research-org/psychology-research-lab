import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/notebooks'))
from helpers.labels_ingest import parse_teds_pages, parse_file, prepare_directory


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
