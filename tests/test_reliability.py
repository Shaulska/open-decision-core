"""Regression tests for the v0.5 declared-evidence reliability fixes."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from odc import audit, load, loads, replay, verify, verify_export
from odc.core import MAX_ID_BYTES, timestamp
from odc.io import MAX_INPUT_BYTES
from test_core import fixture

ROOT = Path(__file__).resolve().parents[1]
GOLDENS = {
    '5': '6543ba0ad7cb10ea964584a544b92ce38d806bc123124bdecbcd9b9cb2a9b1fd',
    '12': '90f86ad6a4aeb9f2f597d130265862f479b468032e98629f0188a9a905421d48',
    '123': '86b637a1de85b8372d3e8eae91a60bdbf9df5c96c44f01f1bdc754cab055465f',
    '1234': 'cdb132e7cd0e5d43130a0c83c5ad2d3580463507e971a2a93b4faf7cf1ac50d6',
    '12345': '010a1c1d72b6d5c90082b98d4a15deeb7b1a88b87a44e8b2da31cd57273028ca',
    '123456': 'b886af2c18d5b9828c36def3da57578e6f88ada492affdb8078cdfe397bf9f5a',
}


class ReliabilityTests(unittest.TestCase):
    def test_fractional_time_and_cross_version_golden_receipts(self):
        for fraction, expected_hash in GOLDENS.items():
            with self.subTest(fraction=fraction):
                expected = datetime(2026, 1, 1, 10, 3, 0,
                                    int(fraction.ljust(6, '0')), tzinfo=timezone.utc)
                for suffix, hour in [('Z', '10'), ('+03:00', '13'), ('-05:00', '05')]:
                    self.assertEqual(timestamp(f'2026-01-01T{hour}:03:00.{fraction}{suffix}'), expected)
                bundle = load(ROOT / 'examples/timely.json')
                bundle['evidence'][0]['available_at'] = f'2026-01-01T10:03:00.{fraction}Z'
                receipt = audit(bundle)
                self.assertEqual(receipt['status'], 'PASS')
                self.assertEqual(receipt['receipt_sha256'], expected_hash)
                self.assertTrue(verify(bundle, receipt))

    def test_strict_json_same_sdk_cli(self):
        invalid = [b'{"x": {"y": 1, "y": 2}}', b'{"x": NaN}', b'{"x": Infinity}',
                   b'{"x": -Infinity}', b'{"x": 1e999}', b'{"x": "\\ud800"}',
                   b'{"\\udfff": 1}', b'{"x": ' + b'9' * 4301 + b'}',
                   b'[' * 2000 + b'0' + b']' * 2000, b'"\xff"']
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.json'
            for raw in invalid:
                with self.subTest(raw=raw[:80]):
                    path.write_bytes(raw)
                    with self.assertRaises(ValueError): loads(raw)
                    with self.assertRaises(ValueError): load(path)
                    result = subprocess.run([sys.executable, '-m', 'odc', 'audit', str(path)],
                                            cwd=ROOT, capture_output=True)
                    self.assertEqual(result.returncode, 4)
                    self.assertNotIn(b'Traceback', result.stderr)
            # Brackets inside strings (including escaped quotes) are not nesting.
            self.assertEqual(loads(json.dumps({'x': '"\\' + '[' * 2000}))['x'], '"\\' + '[' * 2000)
            path.write_bytes(b'\xef\xbb\xbf' + json.dumps(fixture()).encode())
            self.assertEqual(load(path), fixture())
            self.assertEqual(loads(path.read_bytes()), fixture())
            result = subprocess.run([sys.executable, '-m', 'odc', 'audit', str(path)],
                                    cwd=ROOT, capture_output=True)
            self.assertEqual(result.returncode, 0)
            with path.open('wb') as stream:
                stream.truncate(MAX_INPUT_BYTES + 1)
            with self.assertRaisesRegex(ValueError, '32 MiB'): load(path)

    def test_duplicate_parent_does_not_choose_first_copy(self):
        bundle = fixture()
        child = bundle['evidence'][0]
        child['parents'] = ['p']
        parent = dict(child, id='p', feature='parent', parents=[], available_at='2026-01-01T10:02:00Z')
        late = dict(parent, available_at='2026-01-01T11:00:00Z')
        for rows in ([parent, late], [late, parent]):
            bundle['evidence'] = [child, *rows]
            result = audit(bundle)
            self.assertEqual(result['status'], 'BLOCK')
            self.assertEqual({f['code'] for f in result['findings']},
                             {'AMBIGUOUS_EVIDENCE', 'CONFLICTING_ID'})

    def test_truthful_budget_preserves_block_sample(self):
        bundle = fixture()
        unknown = bundle['evidence'][0]
        unknown.update(received_at=None, available_at=None, parents=[])
        late = dict(unknown, id='late', version='2', received_at='2026-01-01T13:00:00Z',
                    available_at='2026-01-01T13:01:00Z')
        bundle['evidence'].append(late)
        bundle['decisions'][0]['evidence_ids'] = ['a', 'late']
        full = audit(bundle)
        with patch('odc.core.MAX_FINDINGS_PER_STATUS', 1):
            short = audit(bundle)
            self.assertTrue(verify(bundle, short))
        self.assertEqual(short['status'], 'BLOCK')
        self.assertEqual(short['counts'], full['counts'])
        self.assertTrue(short['findings_truncated'])
        self.assertEqual({f['status'] for f in short['findings']}, {'BLOCK', 'UNVERIFIED'})
        for severity in short['counts']:
            retained = sum(f['status'] == severity for f in short['findings'])
            self.assertEqual(short['omitted_findings'][severity], short['counts'][severity] - retained)
        self.assertFalse(full['findings_truncated'])
        self.assertFalse(any(full['omitted_findings'].values()))

    def test_review_amplification_case_bounded(self):
        def bad(i):
            return dict(id=f'b{i}', source='s', entity='e', feature='f', version=str(i), value=1,
                        event_time='2027-01-01T00:00:00Z', published_at='2027-01-03T00:00:00Z',
                        received_at='2027-01-02T00:00:00Z', available_at='2026-01-01T00:00:00Z',
                        precision='MINUTE', availability_kind='PROVIDER_PUBLISHED', usage='OBSERVATION', parents=[])
        bundle = dict(schema_version=1, evidence=[bad(i) for i in range(999)],
                      decisions=[dict(id=f'd{k}', decision_at='2026-06-01T00:00:00Z',
                                      evidence_ids=[f'b{i}' for i in range(999)], mode='X') for k in range(10)])
        receipt = audit(bundle)
        self.assertEqual(receipt['status'], 'BLOCK')
        self.assertEqual(receipt['counts'], {'BLOCK': 69930, 'UNVERIFIED': 39970})
        self.assertTrue(receipt['findings_truncated'])
        self.assertLessEqual(len(receipt['findings']), 10000)
        self.assertLess(len(json.dumps(receipt, indent=2, ensure_ascii=False).encode()), 10 * 1024 * 1024)
        self.assertTrue(verify(bundle, receipt))

    def test_byte_budget_and_oversized_ids(self):
        # Escaped control characters expand in JSON, even though each ID has
        # a bounded UTF-8 length. Exercise the byte budget rather than row count.
        b = fixture()
        b['evidence'][0].update(id='a' + '\x00' * (MAX_ID_BYTES - 1), available_at=None)
        b['decisions'][0]['evidence_ids'] = [b['evidence'][0]['id']]
        b['decisions'] = [dict(b['decisions'][0], id='d' + str(i) + '\x00' * 900) for i in range(400)]
        r = audit(b)
        self.assertEqual(r['status'], 'UNVERIFIED')
        self.assertTrue(r['findings_truncated'])
        self.assertLess(len(json.dumps(r, indent=2, ensure_ascii=False).encode()), 3 * 1024 * 1024)
        b = fixture()
        b['evidence'][0]['id'] = 'я' * MAX_ID_BYTES
        b['decisions'][0]['evidence_ids'] = [b['evidence'][0]['id']]
        r = audit(b)
        self.assertEqual(r['status'], 'BLOCK')
        self.assertIn('INVALID_EVIDENCE_ID', {f['code'] for f in r['findings']})

    def test_optional_export_views_are_verified(self):
        export = loads(json.dumps(replay(fixture(), 'd')))
        self.assertTrue(verify_export(export))
        self.assertTrue(verify_export({k: export[k] for k in ('bundle', 'receipt')}))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'replay.json'
            for field in ('evidence', 'decision', 'missing-view'):
                changed = copy.deepcopy(export)
                if field == 'evidence': changed['evidence'][0]['value'] = 999
                elif field == 'decision': changed['decision']['decision_at'] = '1999-01-01T00:00:00Z'
                else: del changed['decision']
                self.assertTrue(verify(changed['bundle'], changed['receipt']))
                self.assertFalse(verify_export(changed))
                path.write_text(json.dumps(changed))
                result = subprocess.run([sys.executable, '-m', 'odc', 'verify-export', str(path)],
                                        cwd=ROOT, capture_output=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(json.loads(result.stdout), {'verified': False, 'audit_status': None})

    def test_explicit_global_and_missing_metadata_semantics(self):
        b = fixture()
        unused = dict(b['evidence'][0], id='unused'); del unused['version']
        b['evidence'].append(unused)
        self.assertIn('INVALID_VERSION_KEY', {f['code'] for f in audit(b)['findings']})
        self.assertEqual(audit(b)['status'], 'BLOCK')
        b = fixture(); b['evidence'][0]['parents'] = None
        self.assertEqual(audit(b)['status'], 'BLOCK')
        del b['evidence'][0]['parents']
        self.assertEqual(audit(b)['status'], 'UNVERIFIED')
        b = fixture(); b['evidence'][0]['available_at'] = '2026-01-01T10:03:00'
        self.assertEqual(audit(b)['status'], 'BLOCK')
