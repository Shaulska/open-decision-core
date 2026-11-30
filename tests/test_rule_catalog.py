"""Semantic fixtures: every rule must be observed, not merely executed."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import random
import unittest
from unittest.mock import patch

from odc import audit, split_check, verify
from odc.core import time_order, timestamp, minute_publication
from odc.rules import AUDIT_RULES, SPLIT_RULES
from test_core import fixture

CUT = '2026-01-01T12:00:00Z'
BAD = '2026-01-01T10:00:00'
EARLY = '2026-01-01T09:00:00Z'
LATE = '2026-01-01T13:00:00Z'


def change_row(**kwargs):
    b = fixture()
    b['evidence'][0].update(kwargs)
    return b


def omit(key):
    b = fixture()
    del b['evidence'][0][key]
    return b


def change_decision(**kwargs):
    b = fixture()
    b['decisions'][0].update(kwargs)
    return b


def add_row(**kwargs):
    b = fixture()
    b['evidence'].append(dict(b['evidence'][0], **kwargs))
    return b


def provider(stamp='2026-01-01T10:01:00Z', **kwargs):
    b = change_row(precision='MINUTE', availability_kind='PROVIDER_PUBLISHED',
                   received_at=None, published_at=stamp, available_at=stamp)
    b['evidence'][0].update(kwargs)
    b['decisions'][0]['mode'] = 'PROVIDER_ASOF'
    return b


def parent_case(overlap=False):
    b = fixture()
    b['evidence'][0]['parents'] = ['p']
    parent = dict(b['evidence'][0], id='p', feature='raw', parents=[],
                  available_at='2026-01-01T10:04:00Z')
    if overlap:
        parent.update(availability_kind='PROVIDER_PUBLISHED', precision='MINUTE',
                      received_at=None, published_at='2026-01-01T10:03:00Z',
                      available_at='2026-01-01T10:03:00Z')
        b['decisions'][0]['mode'] = 'PROVIDER_ASOF'
    b['evidence'].append(parent)
    return b


def audit_cases():
    invalid_registry = add_row(id=None)
    invalid_version = omit('version')
    duplicate = add_row()
    conflict = add_row(value=0)
    duplicate_decision = fixture()
    duplicate_decision['decisions'].append(deepcopy(duplicate_decision['decisions'][0]))
    no_decisions = fixture()
    no_decisions['decisions'] = []
    inside = provider()
    inside['decisions'][0]['decision_at'] = '2026-01-01T10:01:30Z'
    no_local = provider()
    no_local['decisions'][0]['mode'] = 'OBSERVED_REPLAY'
    return {
        'INVALID_EVIDENCE_ID': (invalid_registry, 'BLOCK'),
        'DUPLICATE_EVIDENCE_ID': (duplicate, 'BLOCK'),
        'CONFLICTING_ID': (conflict, 'BLOCK'),
        'INVALID_VERSION_KEY': (invalid_version, 'BLOCK'),
        'DUPLICATE_VERSION_KEY': (add_row(id='b'), 'BLOCK'),
        'INVALID_DECISION_ID': (change_decision(id=None), 'BLOCK'),
        'DUPLICATE_DECISION': (duplicate_decision, 'BLOCK'),
        'INVALID_DECISION_TIME': (change_decision(decision_at=BAD), 'BLOCK'),
        'INVALID_EVIDENCE_REFS': (change_decision(evidence_ids=[]), 'BLOCK'),
        'DECISION_MODE_UNVERIFIED': (change_decision(mode='UNKNOWN'), 'UNVERIFIED'),
        'LINEAGE_CYCLE': (change_row(parents=['a']), 'BLOCK'),
        'MISSING_EVIDENCE': (change_row(parents=['absent']), 'BLOCK'),
        'AMBIGUOUS_EVIDENCE': (conflict, 'BLOCK'),
        'INVALID_EVENT_TIME': (change_row(event_time=BAD), 'BLOCK'),
        'INVALID_PUBLISHED_AT': (change_row(published_at=BAD), 'BLOCK'),
        'INVALID_RECEIVED_AT': (change_row(received_at=BAD), 'BLOCK'),
        'INVALID_AVAILABLE_AT': (change_row(available_at=BAD), 'BLOCK'),
        'UNKNOWN_USAGE': (change_row(usage='UNKNOWN'), 'UNVERIFIED'),
        'FUTURE_OBSERVATION': (change_row(event_time=LATE), 'BLOCK'),
        'UNKNOWN_EVENT_TIME': (omit('event_time'), 'UNVERIFIED'),
        'UNSUPPORTED_PRECISION': (change_row(precision='DAY'), 'UNVERIFIED'),
        'INVALID_MINUTE_BOUNDARY': (provider('2026-01-01T10:01:00.000001Z'), 'BLOCK'),
        'WITHIN_PUBLICATION_MINUTE': (inside, 'UNVERIFIED'),
        'AVAILABILITY_UNVERIFIED': (change_row(availability_kind='UNKNOWN'), 'UNVERIFIED'),
        'MISSING_LOCAL_AVAILABILITY': (omit('received_at'), 'UNVERIFIED'),
        'NO_LOCAL_RECEIPT': (no_local, 'UNVERIFIED'),
        'MISSING_PUBLICATION_TIME': (provider(published_at=None), 'UNVERIFIED'),
        'PUBLICATION_PROXY_MISMATCH': (provider(available_at='2026-01-01T10:02:00Z'), 'UNVERIFIED'),
        'UNKNOWN_AVAILABILITY': (omit('available_at'), 'UNVERIFIED'),
        'LATE_PUBLISHED_AT': (change_row(published_at=LATE), 'BLOCK'),
        'LATE_RECEIVED_AT': (change_row(received_at=LATE), 'BLOCK'),
        'LATE_AVAILABLE_AT': (change_row(available_at=LATE), 'BLOCK'),
        'TIME_ORDER_VIOLATION': (change_row(available_at=EARLY), 'BLOCK'),
        'OBSERVATION_BEFORE_EVENT': (change_row(event_time='2026-01-01T10:01:30Z'), 'BLOCK'),
        'OBSERVATION_TIME_ORDER_UNVERIFIED': (provider(event_time='2026-01-01T10:01:30Z'), 'UNVERIFIED'),
        'MISSING_SOURCE_REF': (omit('source_ref'), 'UNVERIFIED'),
        'MISSING_VALUE': (omit('value'), 'BLOCK'),
        'MISSING_LINEAGE': (omit('parents'), 'UNVERIFIED'),
        'INVALID_LINEAGE': (change_row(parents=None), 'BLOCK'),
        'DERIVED_BEFORE_PARENT': (parent_case(), 'BLOCK'),
        'LINEAGE_TIME_ORDER_UNVERIFIED': (parent_case(True), 'UNVERIFIED'),
        'NO_DECISIONS': (no_decisions, 'UNVERIFIED'),
    }


def split_fixture():
    return dict(fit_at='2026-01-02T00:00:00Z', test_start='2026-01-03T00:00:00Z',
                embargo_seconds=0,
                train=[dict(id='t', group='g1', sample_at='2026-01-01T10:00:00Z',
                            label_available_at='2026-01-01T11:00:00Z')],
                test=[dict(id='v', group='g2', sample_at='2026-01-03T00:00:00Z')])


def split_cases():
    result = {}
    for code in SPLIT_RULES:
        m = split_fixture()
        if code == 'FIT_AFTER_TEST_START': m['fit_at'] = '2026-01-03T01:00:00Z'
        elif code == 'DUPLICATE_ID': m['train'].append(deepcopy(m['train'][0]))
        elif code == 'TEST_BEFORE_START': m['test'][0]['sample_at'] = '2026-01-02T23:59:59Z'
        elif code == 'LATE_TRAIN_LABEL': m['train'][0]['label_available_at'] = '2026-01-02T01:00:00Z'
        elif code == 'TRAIN_AFTER_FIT': m['train'][0].update(sample_at='2026-01-02T01:00:00Z', label_available_at='2026-01-02T02:00:00Z')
        elif code == 'LABEL_BEFORE_SAMPLE': m['train'][0]['label_available_at'] = EARLY
        elif code == 'EMBARGO_VIOLATION': m['embargo_seconds'] = 200000
        elif code == 'SPLIT_ID_OVERLAP': m['test'][0]['id'] = 't'
        elif code == 'SPLIT_GROUP_OVERLAP': m['test'][0]['group'] = 'g1'
        elif code == 'INVALID_OR_INCOMPLETE_MANIFEST': del m['train'][0]['label_available_at']
        else: raise AssertionError('missing independent fixture for '+code)
        result[code] = (m, 'UNVERIFIED' if code == 'INVALID_OR_INCOMPLETE_MANIFEST' else 'BLOCK')
    return result


class RuleTests(unittest.TestCase):
    def test_catalog_fixture_inventory(self):
        self.assertEqual(set(audit_cases()), set(AUDIT_RULES))
        self.assertEqual(set(split_cases()), set(SPLIT_RULES))

    def test_clean_and_equal_boundaries(self):
        self.assertEqual(audit(fixture())['status'], 'PASS')
        b = change_row(published_at=CUT, received_at=CUT, available_at=CUT)
        self.assertEqual(audit(b)['status'], 'PASS')
        t = timestamp(CUT)
        self.assertEqual(time_order(t, t), 'PASS')
        self.assertEqual(time_order(t, t - timedelta(minutes=1), right_minute=True), 'BLOCK')
        self.assertEqual(time_order(t - timedelta(minutes=1), t, left_minute=True), 'PASS')
        m = split_fixture()
        m['fit_at'] = m['test_start']
        m['train'][0].update(sample_at=m['fit_at'], label_available_at=m['fit_at'])
        self.assertEqual(split_check(m)['status'], 'PASS')

    def test_bad_decision_never_silently_dropped(self):
        for bad in (dict(id='invalid', decision_at=BAD), dict(id='d')):
            b = fixture()
            b['decisions'].append(dict(b['decisions'][0], **bad))
            r = audit(b)
            self.assertEqual(r['status'], 'BLOCK')
            self.assertIn('INVALID_DECISION_TIME' if bad['id']=='invalid' else 'DUPLICATE_DECISION',
                          {f['code'] for f in r['findings']})

    def test_resource_limits_fail_closed(self):
        b = parent_case()
        with patch('odc.core.MAX_DEPTH', 0):
            with self.assertRaisesRegex(ValueError, 'traversal limit'):
                audit(b)
        with patch('odc.core.MAX_VISITS', 1):
            with self.assertRaisesRegex(ValueError, 'traversal limit'):
                audit(b)

    def test_unknown_offset_and_embargo_upper_limit(self):
        with self.assertRaises(ValueError):
            timestamp('2026-01-01T12:00:00-00:00')
        m = split_fixture()
        m['embargo_seconds'] = 3153600001
        self.assertEqual(split_check(m), {'status':'UNVERIFIED', 'issues':['INVALID_OR_INCOMPLETE_MANIFEST']})

    def test_minute_proxy_has_no_received_timestamp(self):
        # In the current policy, the reviewer mutation removing the
        # field != 'received_at' condition is semantically equivalent:
        # this branch can only be reached with received_at absent or null.
        for value in (None, '', '2026-01-01T10:01:00Z', 0, False):
            b = provider(received_at=value)
            self.assertEqual(minute_publication(b['evidence'][0]), value is None)
        b = provider()
        del b['evidence'][0]['received_at']
        self.assertTrue(minute_publication(b['evidence'][0]))
        self.assertEqual(audit(b)['status'], 'PASS')
        b = provider(received_at='2026-01-01T10:01:00Z')
        self.assertIn('UNSUPPORTED_PRECISION', {f['code'] for f in audit(b)['findings']})

    def test_metamorphic_dags(self):
        # Fixed seed and generated valid DAGs. These are regression properties,
        # not a sample of real user pipelines or independent accuracy evidence.
        base = datetime(2026, 1, 1, 10, tzinfo=timezone.utc)
        severity = {'PASS':0,'UNVERIFIED':1,'BLOCK':2}
        for seed in range(40):
            rng = random.Random(seed)
            b = fixture()
            rows = []
            for i in range(8):
                end = base + timedelta(minutes=3*i)
                parents = [r['id'] for r in rows if rng.random() < .35]
                row = dict(b['evidence'][0], id=str(i), version=str(i),
                           event_time=(end-timedelta(minutes=2)).isoformat(),
                           published_at=(end-timedelta(minutes=1)).isoformat(),
                           received_at=end.isoformat(), available_at=end.isoformat(), parents=parents)
                if i==0 and seed%3==0: row.update(received_at=None, available_at=None)
                rows.append(row)
            b['evidence'] = rows
            b['decisions'][0]['evidence_ids'] = [r['id'] for r in rows]
            previous = 2
            for minute in range(-4, 29, 4):
                b['decisions'][0]['decision_at'] = (base+timedelta(minutes=minute)).isoformat()
                r = audit(b)
                self.assertLessEqual(severity[r['status']], previous, seed)
                previous = severity[r['status']]
            r = audit(b)
            self.assertTrue(verify(b, r))
            changed = deepcopy(b)
            changed['evidence'].append(dict(rows[-1], id='unused', version='unused', parents=[]))
            self.assertEqual(audit(changed)['status'], r['status'])
            self.assertEqual(audit(changed)['findings'], r['findings'])
            shifted = deepcopy(b)
            shift = timedelta(minutes=60)
            zone = timezone(timedelta(hours=3))
            for row in shifted['evidence']:
                for field in ('event_time','published_at','received_at','available_at'):
                    if row[field] is not None:
                        row[field] = (datetime.fromisoformat(row[field])+shift).astimezone(zone).isoformat()
            d = shifted['decisions'][0]
            d['decision_at'] = (datetime.fromisoformat(d['decision_at'])+shift).astimezone(zone).isoformat()
            self.assertEqual(audit(shifted)['status'], r['status'])
            self.assertEqual(audit(shifted)['findings'], r['findings'])


def audit_test(code):
    def test(self):
        b, expected = audit_cases()[code]
        r = audit(b)
        self.assertEqual(r['status'], expected)
        self.assertIn((code, AUDIT_RULES[code]['status']), {(f['code'],f['status']) for f in r['findings']})
        self.assertTrue(verify(b, r))
    return test


def split_test(code):
    def test(self):
        m, expected = split_cases()[code]
        r = split_check(m)
        self.assertEqual(r['status'], expected)
        self.assertIn(code, r['issues'])
    return test


for name in AUDIT_RULES:
    setattr(RuleTests, 'test_audit_'+name.lower(), audit_test(name))
for name in SPLIT_RULES:
    setattr(RuleTests, 'test_split_'+name.lower(), split_test(name))
