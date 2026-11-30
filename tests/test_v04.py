"""Regression gates for the v0.4 policy and portable replay artifact."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from odc import audit, replay, verify, split_check
from odc.core import MAX_EVIDENCE, time_order, timestamp
from test_core import fixture
import test_core


def proxy(row, stamp):
    return dict(row, precision='MINUTE', availability_kind='PROVIDER_PUBLISHED',
                received_at=None, published_at=stamp, available_at=stamp)


class V04Tests(unittest.TestCase):
    def test_export_contains_exact_scoped_input(self):
        b = fixture()
        b['evidence'].append(dict(b['evidence'][0], id='p', feature='raw'))
        b['evidence'][0]['parents'] = ['p']
        b['evidence'].append(dict(b['evidence'][0], id='unused', feature='unrelated'))
        b['decisions'].append(dict(b['decisions'][0], id='other'))
        r = replay(b, 'd')
        self.assertEqual(len(r['evidence']), 2)
        self.assertEqual(len(r['bundle']['evidence']), 3)
        self.assertEqual(r['bundle']['decisions'], [b['decisions'][0]])
        self.assertTrue(verify(r['bundle'], r['receipt']))
        self.assertFalse(verify(b, r['receipt']))
        tampered = copy.deepcopy(r['bundle'])
        tampered['evidence'][-1]['value'] = 0
        self.assertFalse(verify(tampered, r['receipt']))

    def test_export_preserves_global_conflict(self):
        b = fixture()
        extra = dict(b['evidence'][0], id='unused', feature='other')
        b['evidence'].extend([extra, dict(extra, value=0)])
        r = replay(b, 'd')
        self.assertEqual(len(r['evidence']), 1)
        self.assertEqual(r['receipt']['status'], 'BLOCK')
        self.assertTrue(verify(r['bundle'], r['receipt']))

    def test_cli_portable_verification_is_not_pass(self):
        b = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            original = Path(tmp) / 'input.json'
            export = Path(tmp) / 'replay.json'
            for late, expected, code in [(False, 'PASS', 0), (True, 'BLOCK', 2), (None, 'UNVERIFIED', 3)]:
                b['evidence'][0]['available_at'] = None if late is None else ('2026-01-01T13:00:00Z' if late else '2026-01-01T10:03:00Z')
                original.write_text(json.dumps(b))
                call = lambda *a: subprocess.run([sys.executable, '-m', 'odc', *map(str, a)], capture_output=True, text=True)
                self.assertEqual(call('replay', original, 'd', '-o', export).returncode, code)
                original.unlink()
                check = call('verify-export', export)
                self.assertEqual(check.returncode, 0, check.stderr)
                self.assertEqual(json.loads(check.stdout), {'verified': True, 'audit_status': expected})
                data = json.loads(export.read_text()); data['bundle']['evidence'][0]['value'] = -1
                export.write_text(json.dumps(data))
                self.assertEqual(call('verify-export', export).returncode, 2)
                data['bundle']['evidence'] *= MAX_EVIDENCE + 1
                export.write_text(json.dumps(data))
                self.assertEqual(call('verify-export', export).returncode, 4)

    def test_duplicate_order_independent_verdict(self):
        for value in (42, 0):
            b = fixture(); b['evidence'].append(dict(b['evidence'][0], value=value))
            for rows in (b['evidence'], list(reversed(b['evidence']))):
                b['evidence'] = rows; r = audit(b)
                self.assertEqual(r['status'], 'BLOCK')
                self.assertIn('AMBIGUOUS_EVIDENCE', [f['code'] for f in r['findings']])

    def test_minute_cutoff_and_offset(self):
        b = fixture(); b['evidence'][0] = proxy(b['evidence'][0], '2026-01-01T10:01:00Z')
        b['decisions'][0]['mode'] = 'PROVIDER_ASOF'
        for clock, expected in [('10:00:59.999999Z','BLOCK'), ('10:01:00Z','UNVERIFIED'),
                                ('10:01:59.999999Z','UNVERIFIED'), ('10:02:00Z','PASS'), ('13:02:00+03:00','PASS')]:
            b['decisions'][0]['decision_at'] = '2026-01-01T' + clock
            self.assertEqual(audit(b)['status'], expected, clock)

    def test_interval_order_matrix(self):
        t = lambda s: timestamp('2026-01-01T10:' + s + 'Z')
        for a, b, am, bm, expected in [
            ('01:00','01:00',False,False,'PASS'), ('01:00','01:00',True,True,'UNVERIFIED'),
            ('01:00','02:00',True,False,'PASS'), ('02:00','01:00',False,True,'BLOCK'),
            ('01:30','01:00',False,True,'UNVERIFIED'), ('01:00','01:00',False,True,'PASS'),
            ('01:00','01:59.999999',True,False,'UNVERIFIED'), ('03:00','02:00',True,True,'BLOCK')]:
            self.assertEqual(time_order(t(a), t(b), am, bm), expected)

    def test_lineage_and_mixed_modes(self):
        b = fixture(); child = b['evidence'][0]; child['parents'] = ['p']
        parent = dict(child, id='p', feature='raw', parents=[])
        b['evidence'].append(proxy(parent, '2026-01-01T10:04:00Z'))
        b['decisions'][0]['mode'] = 'PROVIDER_ASOF'
        self.assertEqual(audit(b)['status'], 'BLOCK')
        b['evidence'][1] = proxy(parent, '2026-01-01T10:03:00Z')
        self.assertEqual(audit(b)['status'], 'UNVERIFIED')
        b['evidence'][1] = proxy(parent, '2026-01-01T10:02:00Z')
        self.assertEqual(audit(b)['status'], 'PASS')
        b['decisions'][0]['mode'] = 'OBSERVED_REPLAY'
        self.assertEqual(audit(b)['status'], 'UNVERIFIED')

    def test_observation_before_event_and_usage_controls(self):
        b = fixture(); row = b['evidence'][0]; row['event_time'] = '2026-01-01T10:05:00Z'
        self.assertIn('OBSERVATION_BEFORE_EVENT', [f['code'] for f in audit(b)['findings']])
        for usage in ('SCHEDULED', 'FORECAST'):
            row['usage'] = usage; self.assertEqual(audit(b)['status'], 'PASS')

    def test_scope_and_precedence(self):
        b = fixture(); b['decisions'][0]['evidence_ids'] = []
        self.assertEqual(audit(b)['status'], 'BLOCK')
        b['decisions'] = []; self.assertEqual(audit(b)['status'], 'UNVERIFIED')
        b = fixture(); b['evidence'][0]['parents'] = None
        b['decisions'].append(dict(b['decisions'][0], id='other', mode='UNKNOWN'))
        r = audit(b); self.assertEqual(r['status'], 'BLOCK')
        self.assertEqual({f['decision'] for f in r['findings']}, {'d', 'other'})

    def test_split_group_contract(self):
        m = test_core.SplitTests().fixture(); m['test'][0]['group'] = m['train'][0]['group']
        self.assertEqual(split_check(m)['status'], 'BLOCK')
        m = test_core.SplitTests().fixture(); m['train'][0]['label_available_at'] = '2026-01-02T01:00:00Z'
        self.assertIn('LATE_TRAIN_LABEL', split_check(m)['issues'])

    def test_policy_identity_and_legacy_receipt(self):
        b = fixture(); r = audit(b)
        self.assertEqual(r['policy'], 'temporal-evidence-v0.5')
        self.assertFalse(verify(b, dict(r, policy='temporal-evidence-v0.3')))
