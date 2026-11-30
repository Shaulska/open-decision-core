"""Linux-only bounded-output regression at the full 100,000-visit budget."""
import json
import resource
import time
from odc import audit, verify
from odc.core import MAX_VISITS


def main():
    limit = 256 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    rows = [dict(id=f'b{i}', source='s', entity='e', feature='f', version=str(i),
                 value=1, event_time='2027-01-01T00:00:00Z', published_at='2027-01-03T00:00:00Z',
                 received_at='2027-01-02T00:00:00Z', available_at='2026-01-01T00:00:00Z',
                 precision='MINUTE', availability_kind='PROVIDER_PUBLISHED', usage='OBSERVATION',
                 parents=[]) for i in range(1000)]
    ids = [r['id'] for r in rows]
    b = dict(schema_version=1, evidence=rows,
             decisions=[dict(id=f'd{i}', decision_at='2026-06-01T00:00:00Z',
                             mode='X', evidence_ids=ids) for i in range(100)])
    visits = len(ids) * len(b['decisions'])
    assert visits == MAX_VISITS
    start = time.perf_counter()
    r = audit(b)
    duration = time.perf_counter() - start
    assert r['status'] == 'BLOCK'
    assert r['counts'] == {'BLOCK':700000,'UNVERIFIED':400100}, r['counts']
    assert r['findings_truncated']
    for s in r['counts']:
        assert sum(f['status']==s for f in r['findings']) + r['omitted_findings'][s] == r['counts'][s]
    output_bytes = len(json.dumps(r, indent=2, ensure_ascii=False).encode('utf-8'))
    assert output_bytes <= 10*1024*1024
    assert verify(b,r)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    assert rss <= 256*1024
    print(json.dumps(dict(visits=visits, counts=r['counts'], retained=len(r['findings']),
                          output_bytes=output_bytes, peak_rss_kib=rss, address_space_limit_bytes=limit,
                          audit_seconds=round(duration,3), verified=True), indent=2))


if __name__ == '__main__':
    main()
