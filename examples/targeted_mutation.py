"""Reproduce the review's 24 source mutations, mapped onto v0.5.

Only semantic tests are used, never source-inventory tests. Equivalent M10
is executed but excluded from the kill-rate denominator with a documented proof.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
M = [
('if left_end <= right:', 'if left_end < right:'),
('(right_minute and left == right_end)', '(False)'),
('times.get(field,cutoff) > cutoff', 'times.get(field,cutoff) >= cutoff'),
('times[a]>times[b]', 'times[a]>=times[b]'),
('if depth > MAX_DEPTH or visits > MAX_VISITS', 'if depth > MAX_DEPTH*1000 or visits > MAX_VISITS*1000'),
('if rid in active:', 'if False:'),
("finding('AMBIGUOUS_EVIDENCE','BLOCK',rid,did); return", 'pass'),
("finding('PUBLICATION_PROXY_MISMATCH','UNVERIFIED',rid,did)", 'pass'),
('if start.second or start.microsecond:', 'if start.second:'),
("right_minute=minute_proxy and field != 'received_at'", 'right_minute=minute_proxy'),
("finding('OBSERVATION_TIME_ORDER_UNVERIFIED','UNVERIFIED',rid,did)", 'pass'),
("if not identity(row.get('source_ref')): finding('MISSING_SOURCE_REF','UNVERIFIED',rid,did)", 'pass'),
("if 'value' not in row: finding('MISSING_VALUE','BLOCK',rid,did)", 'pass'),
("finding('DUPLICATE_DECISION','BLOCK',did,did); continue", 'continue'),
("finding('INVALID_DECISION_TIME','BLOCK',did,did); continue", 'continue'),
("value.endswith('-00:00')", 'False'),
("if label and sample and label<sample: issues.add('LABEL_BEFORE_SAMPLE')", 'pass'),
("if sample and test_start and sample<test_start: issues.add('TEST_BEFORE_START')", 'pass'),
("if fit and test_start and fit>test_start: issues.add('FIT_AFTER_TEST_START')", 'pass'),
('not 0<=embargo<=3153600000', 'not 0<=embargo'),
("elif order == 'UNVERIFIED':\n                        finding('LINEAGE_TIME_ORDER_UNVERIFIED'", "elif False:\n                        finding('LINEAGE_TIME_ORDER_UNVERIFIED'"),
("if usage == 'OBSERVATION' and 'event_time' not in times:", 'if False:'),
("finding('INVALID_VERSION_KEY','BLOCK',rid); conflicted.add(rid)", 'pass'),
("if not decisions: finding('NO_DECISIONS','UNVERIFIED',None)", 'pass')
]
EQUIVALENT = {10: 'minute_publication requires received_at absent/null; times includes received_at only when non-null.'}


def run():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)/'repo'
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns('.git','__pycache__','.venv','build','*.egg-info'))
        path = work/'odc/core.py'
        source = path.read_text()
        cmd = [sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_rule_catalog.py','-q']
        def tests():
            r = subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=60)
            log = r.stdout+r.stderr
            n = re.search(r'Ran (\d+) tests?',log)
            if not n: raise RuntimeError('test runner did not execute: '+log)
            return r.returncode,int(n[1]),log
        rc,n,_ = tests()
        if rc != 0: raise RuntimeError('unmutated baseline failed')
        out=[]
        for i,(old,new) in enumerate(M,1):
            if source.count(old)!=1:
                raise RuntimeError(f'M{i:02d}: expected unique mutation target')
            mutated=source.replace(old,new,1)
            compile(mutated,str(path),'exec')
            path.write_text(mutated)
            rc,count,log=tests()
            if count!=n: raise RuntimeError(f'M{i:02d}: different test count')
            state='EQUIVALENT' if i in EQUIVALENT and rc==0 else 'KILLED' if rc!=0 else 'SURVIVED'
            failures=re.findall(r'^(?:FAIL|ERROR): (.*)$',log,re.M)
            out.append(dict(id=f'M{i:02d}',state=state,target=old,replacement=new,
                            equivalence=EQUIVALENT.get(i), failing_tests=failures))
            print(f'M{i:02d}: {state}',flush=True)
        path.write_text(source)
    return dict(tests_per_run=n, total=len(out), killed=sum(r['state']=='KILLED' for r in out),
                equivalent=sum(r['state']=='EQUIVALENT' for r in out),
                survived=sum(r['state']=='SURVIVED' for r in out),mutations=out)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    result=run()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='mutations'},indent=2))
    return int(result['survived']!=0 or result['equivalent']!=len(EQUIVALENT))


if __name__=='__main__':
    raise SystemExit(main())
