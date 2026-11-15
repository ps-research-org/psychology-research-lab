import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/notebooks'))
from helpers.quality import load_rules, code_maps, rule_fingerprint


class QualityTests(unittest.TestCase):
    def test_nonresponse_is_not_every_unknown_or_every_minus_nine(self):
        rows = [dict(variable='ATTEND', code=5, label='Some attendance, frequency is unknown'),
                dict(variable='ATTEND', code=-9, label='Missing/unknown/not collected/invalid'),
                dict(variable='SUBSTANCE', code=-9, label='No substances reported')]
        allowed, missing = code_maps(rows, {'ATTEND', 'SUBSTANCE'})
        self.assertEqual(missing, {'ATTEND': [-9]})
        self.assertEqual(allowed['SUBSTANCE'], [-9])

    def test_incomplete_duplicate_or_malformed_reference_is_blocked(self):
        good = dict(variable='REFERRAL', code=7, label='Court')
        for rows, columns in [([good], {'REFERRAL', 'OUTCOME'}),
                              ([good, good], {'REFERRAL'}),
                              ([dict(good, code='7')], {'REFERRAL'}),
                              ([dict(good, label='')], {'REFERRAL'})]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                code_maps(rows, columns)

    def test_rules_fail_closed_on_path_threshold_and_unknown_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config/data_quality/rules.json'
            path.parent.mkdir(parents=True)
            valid = dict(version='v1', required_columns='all', max_invalid_rows=0)
            path.write_text(json.dumps(valid))
            self.assertEqual(load_rules(directory, 'config/data_quality/rules.json', ['id'])['required_columns'], ['id'])
            for change in [dict(max_invalid_rows=1), dict(required_columns=['missing']), dict(typo=True)]:
                path.write_text(json.dumps(dict(valid, **change)))
                with self.assertRaises(ValueError): load_rules(directory, 'config/data_quality/rules.json', ['id'])
            for relative in ['/tmp/rules.json', 'config/data_quality/../rules.json', 'src/sql/rules.json', 'src/quality/rules.json']:
                with self.assertRaises(ValueError): load_rules(directory, relative, ['id'])

    def test_validation_version_changes_with_reference_and_rules(self):
        rules = dict(version='v1')
        original = rule_fingerprint(rules, {'x': 'int'}, {'x': [1]}, {})
        self.assertEqual(original, rule_fingerprint(copy.deepcopy(rules), {'x': 'int'}, {'x': [1]}, {}))
        self.assertNotEqual(original, rule_fingerprint(rules, {'x': 'int'}, {'x': [1, 2]}, {}))
        self.assertNotEqual(original, rule_fingerprint(rules, {'x': 'bigint'}, {'x': [1]}, {}))

    def test_rule_symlink_cannot_escape_configuration_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root / 'outside.json'
            outside.write_text(json.dumps(dict(version='v1', required_columns='all', max_invalid_rows=0)))
            rules = root / 'config/data_quality/rules.json'
            rules.parent.mkdir(parents=True)
            rules.symlink_to(outside)
            with self.assertRaises(ValueError):
                load_rules(root, 'config/data_quality/rules.json', ['id'])
