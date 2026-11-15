"""Execute the view's joins/projection against fixtures using SQLite adapters for Spark map functions."""
import json
import re
import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/notebooks'))
from helpers.ddl_deploy import plan, statements, _table_columns


class ReadableViewTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        ddl = (ROOT / 'src/sql/ddl/table/teds/teds_d.sql').read_text()
        self.columns = [c[0] for c in _table_columns(next(s for s in statements(ddl) if ':silver_schema' in s))]
        self.db.execute('CREATE TABLE observations (' + ', '.join(
            f'`{c}` ' + ('TEXT' if c.startswith('_') else 'INTEGER') for c in self.columns) + ')')
        self.db.execute('CREATE TABLE labels (_source_release TEXT, variable TEXT, code INTEGER, label TEXT)')
        for case, release in [(1, 'first'), (2, 'second'), (3, 'unmapped'), (4, 'first')]:
            data = dict(CASEID=case, DISYR=2024, AGE=7, SEX=2, SUB1=2, SUB2=3, SUB3=-9,
                        SUB1_D=2, SUB2_D=1, SUB3_D=4,
                        RACE=-9, CBSA2020=12345, _source_release=release, _source_sha256=str(case) * 64)
            if case == 4:
                data.update(SUB1=1, SUB2=-9, SUB3=None, SUB1_D=1, SUB2_D=None, SUB3_D=-9)
            self.db.execute('INSERT INTO observations VALUES (' + ','.join('?' for _ in self.columns) + ')',
                            [data.get(c) for c in self.columns])
        for release, age in [('first', '35-39 years old'), ('second', 'Different release label')]:
            self.db.executemany('INSERT INTO labels VALUES (?, ?, ?, ?)', [
                (release, 'AGE', 7, age), (release, 'SEX', 2, 'Female'),
                (release, 'SUB1', 2, 'Alcohol'), (release, 'SUB2', 3, 'Marijuana/hashish'),
                (release, 'SUB3', -9, 'Missing'), (release, 'SUB1_D', 2, 'Alcohol'),
                (release, 'SUB2_D', 1, 'None'), (release, 'SUB3_D', 4, 'Heroin'),
                (release, 'RACE', -9, 'Missing')])
        # Adapters implement Spark collection semantics for small test fixtures.
        self.db.create_function('CONCAT', -1, lambda *args: None if None in args else ''.join(map(str, args)))
        self.db.create_function('NAMED_STRUCT', 4, lambda k, key, v, value: json.dumps([key, value]))
        class CollectList:
            def __init__(self): self.entries = []
            def step(self, value): self.entries.append(json.loads(value))
            def finalize(self): return json.dumps(self.entries)
        self.db.create_aggregate('COLLECT_LIST', 1, CollectList)
        def make_map(entries):
            result = {}
            for key, value in json.loads(entries):
                if key is None or key in result:
                    raise ValueError('Invalid or duplicate map key')
                result[key] = value
            return json.dumps(result)
        self.db.create_function('MAP_FROM_ENTRIES', 1, make_map)
        self.db.create_function('ARRAY', -1, lambda *values: json.dumps(values))
        self.db.create_function('ARRAY_DISTINCT', 1,
                                lambda values: json.dumps(list(dict.fromkeys(json.loads(values)))))
        self.db.create_function('CONCAT_WS', 2,
                                lambda sep, values: sep.join(v for v in json.loads(values) if v is not None))
        self.db.create_function('TRY_ELEMENT_AT', 2,
                                lambda mapping, key: json.loads(mapping).get(key) if mapping and key else None)
        sql = (ROOT / 'src/sql/ddl/view/teds/teds_d_readable.sql').read_text()
        self.query = sql.split('AS\n', 1)[1]
        for name, table in [('teds_d_labels', 'labels'), ('teds_d', 'observations')]:
            self.query = self.query.replace(f"IDENTIFIER(:catalog || '.' || :silver_schema || '.{name}')", table)
        # SQLite calls its string cast TEXT; the checked-in SQL remains Databricks SQL.
        self.query = self.query.replace(' AS STRING)', ' AS TEXT)')

    def test_labels_replace_codes_without_multiplying_or_dropping_rows(self):
        rows = {r['CASEID']: dict(r) for r in self.db.execute(self.query)}
        self.assertEqual(set(rows), {1, 2, 3, 4})
        first = rows[1]
        self.assertEqual((first['AGE'], first['SEX'], first['RACE']),
                         ('35-39 years old', 'Female', 'Missing'))
        self.assertEqual(first['substances_used'], 'Alcohol, Marijuana/hashish, Heroin')
        self.assertIsNone(rows[3]['substances_used'])  # No mappings: never emit raw codes.
        self.assertIsNone(rows[4]['substances_used'])  # None/missing codes are not substances.
        self.assertEqual(rows[2]['AGE'], 'Different release label')
        self.assertIsNone(rows[3]['AGE'])  # Missing release lookup retains episode, not raw code.
        self.assertIsNone(first['EDUC'])  # Null source values remain null.
        self.assertEqual(first['DISYR'], 2024)
        self.assertEqual(first['_source_release'], 'first')
        omitted = {c for c in self.columns if c.startswith(('SUB', 'ROUTE', 'FRSTUSE'))
                   or c.endswith('FLG') or re.fullmatch(r'FREQ[123](_D)?', c)}
        omitted |= {'CBSA2020', 'IDU', 'ALCDRUG', 'METHUSE'}
        self.assertEqual(set(first), (set(self.columns) - omitted) | {'substances_used'})
        self.assertIn('FREQ_ATND_SELF_HELP', first)
        categorical = set(first) - {'CASEID', 'DISYR'} - {c for c in first if c.startswith('_')}
        self.assertTrue(all(first[c] is None or isinstance(first[c], str) for c in categorical))

    def test_duplicate_lookup_keys_fail_instead_of_multiplying_episodes(self):
        self.db.execute("INSERT INTO labels VALUES ('first', 'AGE', 7, 'Conflicting label')")
        with self.assertRaises(sqlite3.OperationalError):
            self.db.execute(self.query).fetchall()

    def test_deployment_dependency_order(self):
        entries = plan(ROOT)
        view = next(e for e in entries if e['name'] == 'teds_d_readable')
        self.assertEqual(view['schema_parameter'], 'gold_schema')
        for name in ('teds_d', 'teds_d_labels'):
            prerequisite = next(e for e in entries if e['name'] == name and e['schema_parameter'] == 'silver_schema')
            self.assertLess(entries.index(prerequisite), entries.index(view))


if __name__ == '__main__':
    unittest.main()
