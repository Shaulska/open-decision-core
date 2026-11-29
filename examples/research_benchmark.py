"""Controlled comparison of declared temporal evidence checks, not ML accuracy."""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import platform
import statistics
import time
import tracemalloc

from odc import audit, split_check, verify
from odc.core import digest, MAX_EVIDENCE
from examples.ml_lagged import materialize, read_archive, select_cutoffs, synthetic_rows

HERE = Path(__file__).resolve().parent
METHODS = ("event_only", "availability_only", "odc")
VERDICTS = ("PASS", "BLOCK", "UNVERIFIED")
CUTOFF = datetime(2024, 1, 1, 12, tzinfo=timezone.utc)


def dt(minutes=0, microseconds=0):
    return (CUTOFF + timedelta(minutes=minutes, microseconds=microseconds)).isoformat()


def parse(value):
    # Deliberately simple baseline parser; no ODC temporal rules reused.
    if not isinstance(value, str):
        raise ValueError("missing time")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.utcoffset() is None:
        raise ValueError("missing offset")
    return result


def collapse(statuses):
    return "BLOCK" if "BLOCK" in statuses else "UNVERIFIED" if "UNVERIFIED" in statuses else "PASS"


def compare_point(value, cutoff):
    try:
        return "BLOCK" if parse(value) > parse(cutoff) else "PASS"
    except (ValueError, TypeError, OverflowError):
        return "UNVERIFIED"


def direct_baseline(bundle, field):
    """Exact direct references, shared basic missing/duplicate reference checks.

    No lineage traversal, global registry validation, precision interval, mode,
    or receipt. event_only checks OBSERVATION event_time; explicitly known
    SCHEDULED/FORECAST are allowed as future targets (not proof of availability).
    availability_only compares available_at as a point for direct records.
    """
    if not bundle["decisions"]:
        return "UNVERIFIED"
    index = {}
    for row in bundle["evidence"]:
        index.setdefault(row["id"], []).append(row)
    statuses = []
    for d in bundle["decisions"]:
        refs = d["evidence_ids"]
        if not refs or len(set(refs)) != len(refs):
            statuses.append("BLOCK")
            continue
        for rid in refs:
            candidates = index.get(rid, [])
            if len(candidates) != 1:
                statuses.append("BLOCK")
                continue
            row = candidates[0]
            if field == "event_time":
                if row.get("usage") in ("SCHEDULED", "FORECAST"):
                    statuses.append("PASS")
                    continue
                if row.get("usage") != "OBSERVATION":
                    statuses.append("UNVERIFIED")
                    continue
            statuses.append(compare_point(row.get(field), d["decision_at"]))
    return collapse(statuses)


def split_baseline(manifest, check_labels):
    # Both check sample chronology and ID overlap; second also checks labels.
    fit, start = manifest["fit_at"], manifest["test_start"]
    statuses = [compare_point(fit, start)]
    train, test = manifest["train"], manifest["test"]
    if {r["id"] for r in train} & {r["id"] for r in test}:
        statuses.append("BLOCK")
    for row in train:
        statuses.append(compare_point(row.get("sample_at"), fit))
        if check_labels:
            statuses.append(compare_point(row.get("label_available_at"), fit))
    for row in test:
        statuses.append(compare_point(start, row.get("sample_at")))
    return collapse(statuses)


def record(rid="a", **kwargs):
    row = dict(id=rid, source="controlled", entity=rid, feature="value",
               version="1", value=42, event_time=dt(-10), published_at=None,
               received_at=dt(-5), available_at=dt(-5), precision="SECOND",
               availability_kind="OBSERVED", usage="OBSERVATION",
               source_ref="synthetic:research-v1", parents=[])
    row.update(kwargs)
    return row


def bundle(rows, refs=None, cutoff=None, mode="OBSERVED_REPLAY"):
    return dict(schema_version=1, evidence=rows,
                decisions=[dict(id="d", decision_at=cutoff or dt(),
                                evidence_ids=refs if refs is not None else ["a"], mode=mode)])


def proxy(rid="a", minute=-1, **kwargs):
    return record(rid, published_at=dt(minute), received_at=None,
                  available_at=dt(minute), precision="MINUTE",
                  availability_kind="PROVIDER_PUBLISHED", **kwargs)


def contract_cases():
    old = record()
    later = record("later", entity="a", version="2", received_at=dt(1), available_at=dt(1))
    late = record("p", received_at=dt(1), available_at=dt(1))
    unknown = record("p", received_at=None, available_at=None)
    child = record(parents=["p"])
    future = record(event_time=dt(1), received_at=dt(2), available_at=dt(2))
    return {
        "future-observation": bundle([future]),
        "future-schedule": bundle([record(event_time=dt(60), usage="SCHEDULED")]),
        "future-forecast": bundle([record(event_time=dt(60), usage="FORECAST")]),
        "minute-before": bundle([proxy(minute=0)], cutoff=dt(0,-1), mode="PROVIDER_ASOF"),
        "minute-start": bundle([proxy(minute=0)], mode="PROVIDER_ASOF"),
        "minute-end-minus-us": bundle([proxy(minute=0)], cutoff=dt(1,-1), mode="PROVIDER_ASOF"),
        "minute-end": bundle([proxy(minute=0)], cutoff=dt(1), mode="PROVIDER_ASOF"),
        "minute-parent-overlap": bundle([proxy(parents=["p"]), proxy("p")], mode="PROVIDER_ASOF"),
        "late-parent": bundle([child, late]),
        "unknown-parent": bundle([child, unknown]),
        "proxy-in-local-mode": bundle([proxy()]),
        "unused-late-version": bundle([old, later]),
        "duplicate-id": bundle([old, deepcopy(old)]),
        "missing-parent": bundle([child]),
        "cycle": bundle([child, record("p", parents=["a"])]),
        "unknown-plus-late": bundle([record(parents=["p","q"]), unknown,
                                    record("q", received_at=dt(1), available_at=dt(1))]),
        "empty-scope": dict(schema_version=1, evidence=[old], decisions=[]),
        "equal-exact-time": bundle([record(parents=["p"]), record("p")]),
    }


def split_cases():
    base = dict(fit_at=dt(-30), test_start=dt(), embargo_seconds=0,
                train=[dict(id="t", group="g1", sample_at=dt(-120), label_available_at=dt(-60))],
                test=[dict(id="v", group="g2", sample_at=dt(5))])
    cases = {"clean-disjoint": base}
    for key in ("late-label", "train-after-fit", "shared-group", "embargo", "unknown-label"):
        m = deepcopy(base)
        if key == "late-label": m["train"][0]["label_available_at"] = dt(-20)
        elif key == "train-after-fit": m["train"][0].update(sample_at=dt(-20), label_available_at=dt(-15))
        elif key == "shared-group": m["test"][0]["group"] = "g1"
        elif key == "embargo": m["embargo_seconds"] = 7200
        else: del m["train"][0]["label_available_at"]
        cases[key] = m
    return cases


def evaluate_case(name, family, expected, value):
    if family == "split":
        result = split_check(value)
        actual = dict(event_only=split_baseline(value, False),
                      availability_only=split_baseline(value, True), odc=result["status"])
        details = result
    else:
        result = audit(value)
        if not verify(value, result):
            raise AssertionError("receipt failed verification")
        actual = dict(event_only=direct_baseline(value, "event_time"),
                      availability_only=direct_baseline(value, "available_at"), odc=result["status"])
        details = result
    return dict(id=name, family=family, expected=expected, actual=actual,
                input=value, odc_result=details)


def metrics(rows):
    result = {}
    for method in METHODS:
        matrix = {e: {a: 0 for a in VERDICTS} for e in VERDICTS}
        for row in rows:
            matrix[row["expected"]][row["actual"][method]] += 1
        result[method] = dict(matrix=matrix,
                              matched=sum(matrix[v][v] for v in VERDICTS),
                              false_pass_on_block=matrix["BLOCK"]["PASS"],
                              false_block_on_pass=matrix["PASS"]["BLOCK"],
                              pass_on_unknown=matrix["UNVERIFIED"]["PASS"],
                              unresolved_by_expected={v: matrix[v]["UNVERIFIED"] for v in VERDICTS})
    return result


def operational_cases():
    out = []
    for name, bad in (("invalid-bundle", {"schema_version":0}),
                      ("over-budget", bundle([record()] * (MAX_EVIDENCE+1)))):
        try:
            audit(bad)
        except ValueError as exc:
            out.append(dict(id=name, actual="ERROR", reason=str(exc)))
        else:
            raise AssertionError("invalid input did not fail closed: "+name)
    return out


def profile_inputs():
    # Valid DAGs with distinct IDs; separate stress of width, shared ancestry,
    # and many cutoffs. Limits kept below declared budgets.
    root = record("root")
    wide = [record("r"+str(i)) for i in range(1000)]
    shared = [root]+[record("r"+str(i), parents=["root"]) for i in range(999)]
    multi = [root]+[record("r"+str(i), parents=["root"]) for i in range(199)]
    many = bundle(multi, ["r"+str(i) for i in range(199)])
    many["decisions"] = [dict(many["decisions"][0], id="d"+str(i), decision_at=dt(i)) for i in range(100)]
    return {"wide":bundle(wide,[r["id"] for r in wide]),
            "shared":bundle(shared,[r["id"] for r in shared[1:]]),
            "many-decisions":many}


def profile(repeats=3):
    result = []
    for name, value in profile_inputs().items():
        samples = []
        for _ in range(repeats):
            start = time.perf_counter()
            receipt = audit(value)
            samples.append(time.perf_counter()-start)
            assert receipt["status"] == "PASS"
        tracemalloc.start()
        receipt = audit(value)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        start = time.perf_counter()
        digest(value)
        digest_ms = (time.perf_counter()-start)*1000
        result.append(dict(profile=name, evidence=len(value["evidence"]), decisions=len(value["decisions"]),
                           median_audit_ms=round(statistics.median(samples)*1000,3),
                           standalone_input_digest_ms=round(digest_ms,3),
                           python_peak_bytes=peak, receipt_bytes=len(json.dumps(receipt).encode()),
                           input_bytes=len(json.dumps(value).encode()), repeats=repeats))
    return result


def run(rows, synthetic=False, with_profile=False):
    manifest = json.loads((HERE / "research_manifest.json").read_text())
    records = []
    cutoffs, excluded = select_cutoffs(rows)
    for cutoff in cutoffs:
        for scenario, expected in manifest["uci"].items():
            _, value = materialize(rows, cutoff, scenario, synthetic)
            records.append(evaluate_case(cutoff.isoformat()+":"+scenario, "lagged", expected, value))
    for name, value in contract_cases().items():
        records.append(evaluate_case(name, "contract", manifest["contract"][name], value))
    for name, value in split_cases().items():
        records.append(evaluate_case(name, "split", manifest["split"][name], value))
    errors = operational_cases()
    assert {e["id"]:e["actual"] for e in errors} == manifest["operational"]
    mismatch = [r["id"] for r in records if r["actual"]["odc"] != r["expected"]]
    result = dict(dataset="synthetic-test" if synthetic else "UCI-275",
                  manifest_sha256=digest(manifest), python=platform.python_version(),
                  selected_cutoffs=[c.isoformat() for c in cutoffs], excluded_candidates=excluded,
                  case_count=len(records), expected=dict(Counter(r["expected"] for r in records)),
                  aggregate=metrics(records),
                  by_family={k:metrics([r for r in records if r["family"]==k])
                             for k in ("lagged","contract","split")},
                  mismatches=mismatch, operational=errors, cases=records)
    if with_profile:
        result["profiles"] = profile()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--archive", type=Path)
    src.add_argument("--synthetic", action="store_true")
    p.add_argument("--profile", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    result = run(synthetic_rows() if args.synthetic else read_archive(args.archive),
                 synthetic=args.synthetic, with_profile=args.profile)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("cases","by_family")}, indent=2))
    return int(bool(result["mismatches"]))


if __name__ == "__main__":
    raise SystemExit(main())
