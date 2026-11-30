"""Deterministic checks of declared evidence; never verifies source truth or authorizes action."""
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import json
import re

MAX_EVIDENCE = 10000
MAX_DECISIONS = 1000
MAX_REFERENCES = 1000
MAX_DEPTH = 128
MAX_VISITS = 100000
# Separate severity budgets ensure that a flood of unknowns cannot hide all
# blocking diagnostics. Counters are complete, retained findings are samples.
MAX_FINDINGS_PER_STATUS = 5000
MAX_FINDING_BYTES_PER_STATUS = 2 * 1024 * 1024
MAX_ID_BYTES = 1024
ISO_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def timestamp(value):
    if not isinstance(value, str) or not ISO_TIME.fullmatch(value) or value.endswith('-00:00'):
        raise ValueError('explicit RFC3339 timestamp required')
    # CPython 3.10 accepts only 3 or 6 fractional digits in fromisoformat.
    # Normalize every accepted RFC3339 fraction without changing the input hash.
    normalized = re.sub(r"\.([0-9]{1,6})(?=Z|[+-])",
                        lambda m: "." + m.group(1).ljust(6, "0"), value)
    parsed = datetime.fromisoformat(normalized.replace('Z', '+00:00'))
    if parsed.tzinfo is None or parsed.utcoffset() is None or 'T' not in value:
        raise ValueError('timezone-aware datetime required')
    return parsed.astimezone(timezone.utc)


def time_order(left, right, left_minute=False, right_minute=False):
    """Classify declared left <= right for points or half-open minute intervals."""
    left_end = left + timedelta(minutes=1) if left_minute else left
    right_end = right + timedelta(minutes=1) if right_minute else right
    if left_end <= right:
        return 'PASS'
    if left > right_end or (right_minute and left == right_end):
        return 'BLOCK'
    return 'UNVERIFIED'


def minute_publication(row):
    return (row.get('precision') == 'MINUTE'
            and row.get('availability_kind') == 'PROVIDER_PUBLISHED'
            and row.get('received_at') is None)


def identity(value):
    return isinstance(value, str) and bool(value.strip())


def valid_id(value):
    return (identity(value) and len(value) <= MAX_ID_BYTES
            and len(value.encode('utf-8')) <= MAX_ID_BYTES)


def audit(bundle):
    findings = []
    counts = {'BLOCK': 0, 'UNVERIFIED': 0}
    retained = dict.fromkeys(counts, 0)
    retained_bytes = dict.fromkeys(counts, 0)

    def finding(code, status, record, decision=None):
        counts[status] += 1
        if retained[status] >= MAX_FINDINGS_PER_STATUS:
            return
        item = dict(code=code, status=status, record=record, decision=decision)
        # Include conservative indentation/comma overhead for the CLI pretty JSON.
        size = len(json.dumps(item, indent=2, ensure_ascii=False,
                              allow_nan=False).encode('utf-8')) + 32
        if retained_bytes[status] + size > MAX_FINDING_BYTES_PER_STATUS:
            return
        findings.append(item)
        retained[status] += 1
        retained_bytes[status] += size
    if not isinstance(bundle, dict) or bundle.get('schema_version') != 1 or type(bundle.get('schema_version')) is not int:
        raise ValueError('expected schema_version 1 bundle')
    rows, decisions = bundle.get('evidence'), bundle.get('decisions')
    if not isinstance(rows, list) or not isinstance(decisions, list):
        raise ValueError('evidence and decisions must be lists')
    if len(rows) > MAX_EVIDENCE or len(decisions) > MAX_DECISIONS:
        raise ValueError('bundle exceeds evidence or decision limit')
    evidence, conflicted = {}, set()
    visits = 0
    versions = {}
    for row in rows:
        if not isinstance(row, dict) or not valid_id(row.get('id')):
            finding('INVALID_EVIDENCE_ID', 'BLOCK', None); continue
        rid = row['id']
        if rid in evidence:
            conflicted.add(rid)
            code = 'DUPLICATE_EVIDENCE_ID' if digest(row) == digest(evidence[rid]) else 'CONFLICTING_ID'
            finding(code, 'BLOCK', rid)
            continue
        evidence[rid] = row
        key = tuple(row.get(k) for k in ('source','entity','feature','version'))
        if not all(identity(k) for k in key):
            finding('INVALID_VERSION_KEY','BLOCK',rid); conflicted.add(rid)
        elif key in versions:
            other = versions[key]; conflicted.update((rid,other)); finding('DUPLICATE_VERSION_KEY','BLOCK',rid)
        else: versions[key] = rid
    seen_decisions = set()
    for decision in decisions:
        if not isinstance(decision, dict) or not valid_id(decision.get('id')):
            finding('INVALID_DECISION_ID','BLOCK',None); continue
        did = decision['id']
        if did in seen_decisions:
            finding('DUPLICATE_DECISION','BLOCK',did,did); continue
        seen_decisions.add(did)
        try: cutoff = timestamp(decision.get('decision_at'))
        except (ValueError, TypeError, OverflowError):
            finding('INVALID_DECISION_TIME','BLOCK',did,did); continue
        refs = decision.get('evidence_ids')
        if not isinstance(refs,list) or not refs or len(refs)>MAX_REFERENCES or not all(valid_id(r) for r in refs) or len(set(refs)) != len(refs):
            finding('INVALID_EVIDENCE_REFS','BLOCK',did,did); continue
        if decision.get('mode') not in ('OBSERVED_REPLAY','PROVIDER_ASOF'):
            finding('DECISION_MODE_UNVERIFIED','UNVERIFIED',did,did)
        done, active = set(), set()
        def visit(rid, depth=0):
            nonlocal visits
            visits += 1
            if depth > MAX_DEPTH or visits > MAX_VISITS:
                raise ValueError('lineage exceeds audit traversal limit')
            if rid in active:
                finding('LINEAGE_CYCLE','BLOCK',rid,did); return
            if rid in done: return
            if rid not in evidence:
                finding('MISSING_EVIDENCE','BLOCK',rid,did); return
            if rid in conflicted:
                finding('AMBIGUOUS_EVIDENCE','BLOCK',rid,did); return
            row = evidence[rid]; active.add(rid)
            times = {}
            for field in ('event_time','published_at','received_at','available_at'):
                if row.get(field) is not None:
                    try: times[field] = timestamp(row[field])
                    except (ValueError,TypeError,OverflowError): finding('INVALID_'+field.upper(),'BLOCK',rid,did)
            kind = row.get('availability_kind')
            usage = row.get('usage')
            if usage not in ('OBSERVATION','SCHEDULED','FORECAST'):
                finding('UNKNOWN_USAGE','UNVERIFIED',rid,did)
            if usage == 'OBSERVATION' and times.get('event_time',cutoff) > cutoff:
                finding('FUTURE_OBSERVATION','BLOCK',rid,did)
            if usage == 'OBSERVATION' and 'event_time' not in times:
                finding('UNKNOWN_EVENT_TIME','UNVERIFIED',rid,did)
            minute_proxy = minute_publication(row)
            if row.get('precision') != 'SECOND' and not minute_proxy:
                finding('UNSUPPORTED_PRECISION','UNVERIFIED',rid,did)
            if minute_proxy:
                for field in ('published_at','available_at'):
                    if field in times:
                        start = times[field]
                        if start.second or start.microsecond:
                            finding('INVALID_MINUTE_BOUNDARY','BLOCK',rid,did)
                        elif time_order(start, cutoff, left_minute=True) == 'UNVERIFIED':
                            finding('WITHIN_PUBLICATION_MINUTE','UNVERIFIED',rid,did)
            if kind not in ('OBSERVED','PROVIDER_PUBLISHED'):
                finding('AVAILABILITY_UNVERIFIED','UNVERIFIED',rid,did)
            if kind == 'OBSERVED' and ('received_at' not in times or 'available_at' not in times):
                finding('MISSING_LOCAL_AVAILABILITY','UNVERIFIED',rid,did)
            if kind == 'PROVIDER_PUBLISHED':
                if decision.get('mode') != 'PROVIDER_ASOF': finding('NO_LOCAL_RECEIPT','UNVERIFIED',rid,did)
                if 'published_at' not in times: finding('MISSING_PUBLICATION_TIME','UNVERIFIED',rid,did)
                if 'published_at' in times and times.get('available_at') != times['published_at']:
                    finding('PUBLICATION_PROXY_MISMATCH','UNVERIFIED',rid,did)
            if 'available_at' not in times: finding('UNKNOWN_AVAILABILITY','UNVERIFIED',rid,did)
            for field in ('published_at','received_at','available_at'):
                if times.get(field,cutoff) > cutoff: finding('LATE_'+field.upper(),'BLOCK',rid,did)
            for a,b in [('published_at','received_at'),('published_at','available_at'),('received_at','available_at')]:
                if a in times and b in times and times[a]>times[b]: finding('TIME_ORDER_VIOLATION','BLOCK',rid,did)
            if usage == 'OBSERVATION' and 'event_time' in times:
                before, uncertain = False, False
                for field in ('published_at','received_at','available_at'):
                    if field not in times: continue
                    order = time_order(times['event_time'], times[field],
                                       right_minute=minute_proxy and field != 'received_at')
                    before |= order == 'BLOCK'
                    uncertain |= order == 'UNVERIFIED'
                if before: finding('OBSERVATION_BEFORE_EVENT','BLOCK',rid,did)
                if uncertain: finding('OBSERVATION_TIME_ORDER_UNVERIFIED','UNVERIFIED',rid,did)
            if not identity(row.get('source_ref')): finding('MISSING_SOURCE_REF','UNVERIFIED',rid,did)
            if 'value' not in row: finding('MISSING_VALUE','BLOCK',rid,did)
            parents = row.get('parents')
            if 'parents' not in row:
                finding('MISSING_LINEAGE','UNVERIFIED',rid,did)
            elif not isinstance(parents,list) or len(parents)>MAX_REFERENCES or not all(valid_id(p) for p in parents) or len(set(parents))!=len(parents): finding('INVALID_LINEAGE','BLOCK',rid,did)
            else:
                for parent in parents:
                    visit(parent, depth+1)
                    # There is no single authoritative parent timestamp when
                    # the registry has conflicting IDs or version keys.
                    if parent in conflicted:
                        continue
                    parent_row = evidence.get(parent, {})
                    try:
                        parent_start = timestamp(parent_row.get('available_at'))
                        child_start = times['available_at']
                        parent_minute = minute_publication(parent_row)
                    except (KeyError,ValueError,TypeError,OverflowError):
                        continue
                    order = time_order(parent_start, child_start, parent_minute, minute_proxy)
                    if order == 'BLOCK':
                        finding('DERIVED_BEFORE_PARENT','BLOCK',rid,did)
                    elif order == 'UNVERIFIED':
                        finding('LINEAGE_TIME_ORDER_UNVERIFIED','UNVERIFIED',rid,did)
            active.remove(rid); done.add(rid)
        for rid in refs: visit(rid)
    if not decisions: finding('NO_DECISIONS','UNVERIFIED',None)
    findings.sort(key=lambda f: (f['decision'] or '',f['record'] or '',f['code'],f['status']))
    omitted = {s: counts[s] - retained[s] for s in counts}
    status = 'BLOCK' if counts['BLOCK'] else 'UNVERIFIED' if counts['UNVERIFIED'] else 'PASS'
    result = dict(schema_version=1,policy='temporal-evidence-v0.5',input_sha256=digest(bundle),status=status,counts=counts,decisions=len(decisions),findings=findings,findings_truncated=any(omitted.values()),omitted_findings=omitted,scope='Declared temporal evidence only; no source authentication, predictive validation or action authorization.')
    return dict(result,receipt_sha256=digest(result))


def verify(bundle, receipt):
    """Recompute from original input; no signature or external anchor."""
    try:
        return digest(audit(bundle)) == digest(receipt)
    except (ValueError, TypeError, OverflowError, RecursionError):
        return False


def _replay_views(bundle, decision):
    # Index all valid IDs, retaining duplicate rows for diagnostics.
    indexed = {}
    for row in bundle['evidence']:
        if isinstance(row,dict) and valid_id(row.get('id')):
            indexed.setdefault(row['id'], []).append(row)
    refs = decision['evidence_ids']
    if len(refs) > MAX_REFERENCES:
        raise ValueError('replay exceeds reference limit')
    ids = set(refs)
    pending = list(dict.fromkeys(refs))
    visits = len(refs)
    while pending:
        rid = pending.pop()
        for row in indexed.get(rid, []):
            parents = row.get('parents')
            # A malformed lineage list has no declared valid closure.
            if not isinstance(parents, list) or len(parents) > MAX_REFERENCES:
                continue
            if not all(valid_id(p) for p in parents) or len(set(parents)) != len(parents):
                continue
            visits += len(parents)
            if visits > MAX_VISITS:
                raise ValueError('replay exceeds traversal limit')
            for parent in parents:
                if parent not in ids:
                    ids.add(parent)
                    pending.append(parent)
    return dict(decision=decision,
                evidence=[r for r in bundle['evidence'] if isinstance(r,dict) and valid_id(r.get('id')) and r['id'] in ids])


def replay(bundle, decision_id):
    """Return the full audited scope, checked diagnostic views and receipt."""
    matches = [d for d in bundle['decisions'] if isinstance(d,dict) and d.get('id') == decision_id]
    if not valid_id(decision_id) or len(matches) != 1:
        raise ValueError('expected unique decision ID')
    refs = matches[0].get('evidence_ids')
    if not isinstance(refs, list) or not all(valid_id(x) for x in refs):
        raise ValueError('invalid evidence references')
    scoped = dict(bundle, decisions=matches)
    receipt = audit(scoped)
    return dict(bundle=scoped, **_replay_views(scoped, matches[0]), receipt=receipt)


def export_views_match(export):
    """Check optional redundant diagnostic views against the scoped input.

    The minimal envelope (bundle + receipt) is valid without diagnostic views.
    If one view is supplied, both must match exactly. This is not authentication.
    """
    if 'decision' not in export and 'evidence' not in export:
        return True
    bundle = export['bundle']
    decisions = bundle['decisions']
    if len(decisions) != 1 or 'decision' not in export or 'evidence' not in export:
        return False
    decision = decisions[0]
    if not isinstance(decision, dict) or not isinstance(decision.get('evidence_ids'), list):
        return False
    if not all(valid_id(x) for x in decision['evidence_ids']):
        return False
    return digest(_replay_views(bundle, decision)) == digest(
        dict(decision=export['decision'], evidence=export['evidence']))


def verify_export(export):
    """Verify a portable audit envelope and any supplied diagnostic views."""
    try:
        return verify(export['bundle'], export['receipt']) and export_views_match(export)
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
        return False


def split_check(manifest):
    """Minimal split manifest audit; explicit memberships, label availability, group isolation."""
    issues=set(); incomplete=False
    def read_time(row,key):
        nonlocal incomplete
        try: return timestamp(row[key])
        except (KeyError,ValueError,TypeError,OverflowError): incomplete=True; return None
    if not isinstance(manifest,dict): return {'status':'UNVERIFIED','issues':['INVALID_OR_INCOMPLETE_MANIFEST']}
    fit=read_time(manifest,'fit_at'); test_start=read_time(manifest,'test_start')
    embargo=manifest.get('embargo_seconds',0)
    if type(embargo) is not int or not 0<=embargo<=3153600000: embargo=None; incomplete=True
    if fit and test_start and fit>test_start: issues.add('FIT_AFTER_TEST_START')
    train_ids,test_ids=set(),set(); train_groups,test_groups=set(),set()
    for name,ids,groups in [('train',train_ids,train_groups),('test',test_ids,test_groups)]:
        rows=manifest.get(name)
        if not isinstance(rows,list) or not rows or len(rows)>MAX_EVIDENCE:
            incomplete=True; continue
        for r in rows:
            if not isinstance(r,dict): incomplete=True; continue
            if identity(r.get('id')):
                if r['id'] in ids: issues.add('DUPLICATE_ID')
                ids.add(r['id'])
            else: incomplete=True
            if identity(r.get('group')): groups.add(r['group'])
            else: incomplete=True
            sample=read_time(r,'sample_at')
            if name=='test':
                if sample and test_start and sample<test_start: issues.add('TEST_BEFORE_START')
                continue
            label=read_time(r,'label_available_at')
            if label and fit and label>fit: issues.add('LATE_TRAIN_LABEL')
            if sample and fit and sample>fit: issues.add('TRAIN_AFTER_FIT')
            if label and sample and label<sample: issues.add('LABEL_BEFORE_SAMPLE')
            if label and sample and test_start and embargo is not None:
                if (test_start-max(label,sample)).total_seconds()<embargo: issues.add('EMBARGO_VIOLATION')
    if train_ids & test_ids: issues.add('SPLIT_ID_OVERLAP')
    if train_groups & test_groups: issues.add('SPLIT_GROUP_OVERLAP')
    status='BLOCK' if issues else 'UNVERIFIED' if incomplete else 'PASS'
    if incomplete: issues.add('INVALID_OR_INCOMPLETE_MANIFEST')
    return {'status':status,'issues':sorted(issues)}
