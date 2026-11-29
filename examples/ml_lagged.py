"""Instrumented lagged-feature pilot, not a historical capture or accuracy benchmark."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

from odc import audit, verify

HOUR = timedelta(hours=1)
CLOCK = timezone(timedelta(hours=-5))
SOURCE = "https://archive.ics.uci.edu/dataset/275/bike-sharing-dataset"
CSV_SHA = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
LAGS = (1, 2, 3, 24)
CASES = {
    "timely": "PASS",
    "old-version": "PASS",
    "late-version": "BLOCK",
    "late-parent": "BLOCK",
    "unknown-receipt": "UNVERIFIED",
}
CANDIDATES = tuple(datetime(2011, 1, day, 12, tzinfo=CLOCK) for day in range(25, 32))
CUTOFFS = CANDIDATES[:3]  # synthetic fixture has every hour
FIT_AT = datetime(2011, 1, 21, tzinfo=CLOCK)
FEATURE_NAMES = ("lag_1h", "lag_2h", "lag_3h", "lag_24h", "mean_3h")


def read_archive(path):
    """Read only the pinned hourly CSV; never extract untrusted ZIP paths."""
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo("hour.csv")
        if info.file_size > 4 * 1024 * 1024:
            raise ValueError("hour.csv exceeds size limit")
        raw = archive.read(info)
    if sha256(raw).hexdigest() != CSV_SHA:
        raise ValueError("unexpected UCI hour.csv SHA-256")
    records = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if not row["dteday"].startswith("2011-01-"):
            continue
        dt = datetime.fromisoformat(row["dteday"]).replace(
            hour=int(row["hr"]), tzinfo=CLOCK)
        if dt in records:
            raise ValueError("duplicate January hour")
        records[dt] = (int(row["cnt"]), int(row["instant"]))
    return records


def synthetic_rows():
    """Only for offline integration tests. Never presented as UCI observations."""
    start = datetime(2011, 1, 1, tzinfo=CLOCK)
    return {start + i * HOUR: (10 + i % 24, i + 1) for i in range(31 * 24)}


def lag_values(rows, target):
    """Exact-hour lookup; missing source hours are not zeros or adjacent rows."""
    return [rows[target - lag * HOUR][0] for lag in LAGS]


def select_cutoffs(rows):
    """First three complete noon candidates in a fixed window; no verdict/value selection."""
    selected, excluded = [], []
    for cutoff in CANDIDATES:
        missing = [stamp(t) for t in [cutoff, *(cutoff - lag * HOUR for lag in LAGS)] if t not in rows]
        if missing:
            excluded.append(dict(cutoff=stamp(cutoff), missing_hours=missing))
        elif len(selected) < 3:
            selected.append(cutoff)
    if len(selected) != 3:
        raise ValueError("fewer than three complete noon candidates: " + json.dumps(excluded))
    return selected, excluded


def feature_vector(values):
    return [*values, sum(values[:3]) / 3]


def stamp(value):
    return value.isoformat() if value is not None else None


def materialize(rows, cutoff, scenario, synthetic=False):
    """Generate numeric features and exact references in the same code path.

    Availability, revisions and clock are explicitly simulated, including
    OBSERVED metadata; no historical local receipt is asserted.
    """
    if scenario not in CASES:
        raise ValueError("unknown scenario")
    records = {}
    values, refs = [], []
    src = "synthetic-test" if synthetic else "UCI-275"
    source_version = "synthetic-v1" if synthetic else CSV_SHA
    source_ref = "synthetic:hourly-test" if synthetic else SOURCE
    for lag in LAGS:
        hour = cutoff - lag * HOUR
        count, index = rows[hour]
        end = hour + HOUR
        base = {
            "id": f"raw:{index}:original",
            "source": src, "entity": stamp(hour), "feature": "count",
            "version": source_version + ":scenario-original",
            "value": count, "event_time": stamp(end), "published_at": None,
            "received_at": stamp(end), "available_at": stamp(end),
            "precision": "SECOND", "availability_kind": "OBSERVED",
            "usage": "OBSERVATION", "source_ref": f"{source_ref}#instant={index}",
            "parents": [],
        }
        records[base["id"]] = base
        selected = base
        if lag == 1 and scenario in ("old-version", "late-version", "late-parent"):
            delayed = cutoff + timedelta(minutes=30)
            revision = dict(base, id=f"raw:{index}:revision",
                            version=source_version + ":scenario-revision",
                            received_at=stamp(delayed), available_at=stamp(delayed))
            records[revision["id"]] = revision
            if scenario != "old-version":
                selected = revision
        if lag == 1 and scenario == "unknown-receipt":
            base.update(received_at=None, available_at=None)
        values.append(selected["value"])
        refs.append(selected["id"])
    # A late-version case reports a late materialization honestly.
    # A late-parent case intentionally makes an inconsistent ready-at claim.
    feature_ready = cutoff + timedelta(minutes=30) if scenario == "late-version" else cutoff
    vector = feature_vector(values)
    feature_ids = []
    for name, value, parents in zip(FEATURE_NAMES, vector, [[r] for r in refs] + [refs[:3]]):
        rid = "feature:" + name
        observed_end = max(records[p]["event_time"] for p in parents)
        row = dict(id=rid, source="odc-example-lagged-v1", entity=stamp(cutoff),
                   feature=name, version="lagged-v1:" + scenario, value=value,
                   event_time=observed_end, published_at=None,
                   received_at=stamp(feature_ready), available_at=stamp(feature_ready),
                   precision="SECOND", availability_kind="OBSERVED",
                   usage="OBSERVATION", source_ref="examples/ml_lagged.py", parents=parents)
        records[rid] = row
        feature_ids.append(rid)
    decision = dict(id=scenario, decision_at=stamp(cutoff), mode="OBSERVED_REPLAY",
                    evidence_ids=feature_ids)
    bundle = dict(schema_version=1,
                  experiment=dict(dataset=src, dataset_version=source_version,
                                  availability="SIMULATED_NOT_HISTORICAL_CAPTURE",
                                  scenario=scenario, feature_transform="lagged-v1"),
                  evidence=list(records.values()), decisions=[decision])
    # The actual vector passed to predict is assembled from the registered records.
    return [records[r]["value"] for r in feature_ids], bundle


def diagnostics(bundle, receipt):
    """Example-side context only; authoritative findings remain in the receipt."""
    by_id = {r["id"]: r for r in bundle["evidence"]}
    cutoff = bundle["decisions"][0]["decision_at"]
    result = []
    for f in receipt["findings"]:
        row = by_id.get(f["record"], {})
        parents = [{"id": p, "available_at": by_id[p]["available_at"]}
                   for p in row.get("parents", []) if p in by_id]
        result.append(dict(code=f["code"], record=f["record"], cutoff=cutoff,
                           available_at=row.get("available_at"), parents=parents,
                           next_step="Check the exact source version, local capture and parent availability."))
    return result


def train_model(rows):
    # Model fit is separate, on earlier complete-hour rows; NOT audited by ODC.
    from sklearn.ensemble import HistGradientBoostingRegressor
    import sklearn
    x, y = [], []
    for hour in sorted(rows):
        if hour + HOUR > FIT_AT:
            continue
        try:
            vector = feature_vector(lag_values(rows, hour))
        except KeyError:
            continue
        x.append(vector)
        y.append(rows[hour][0])
    if len(x) < 100:
        raise ValueError("insufficient complete training rows")
    model = HistGradientBoostingRegressor(max_iter=40, random_state=0)
    model.fit(x, y)
    return model, len(x), sklearn.__version__


def run(rows, output, synthetic=False, with_model=True):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    model, ntrain, version = train_model(rows) if with_model else (None, None, None)
    results = []
    cutoffs, excluded = select_cutoffs(rows)
    for cutoff in cutoffs:
        reference_vector = None
        for scenario, expected in CASES.items():
            vector, bundle = materialize(rows, cutoff, scenario, synthetic)
            if reference_vector is None:
                reference_vector = vector
            if vector != reference_vector:
                raise AssertionError("paired scenarios must use equal numeric vectors")
            receipt = audit(bundle)
            if receipt["status"] != expected or not verify(bundle, receipt):
                raise AssertionError(f"{cutoff} {scenario}: unexpected audit or verification")
            name = f"{cutoff:%Y%m%dT%H}-{scenario}.json"
            artifact = dict(bundle=bundle, receipt=receipt)
            (output / name).write_text(json.dumps(artifact, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            # Example gate (not authorization): model never sees blocked/unknown features.
            predicted = float(model.predict([vector])[0]) if model is not None and receipt["status"] == "PASS" else None
            results.append(dict(cutoff=stamp(cutoff), scenario=scenario, expected=expected,
                                actual=receipt["status"], artifact=name,
                                predicted=predicted, diagnostics=diagnostics(bundle, receipt)))
    summary = dict(dataset="synthetic-test" if synthetic else "UCI-275",
                   data_sha256=None if synthetic else CSV_SHA,
                   scope="Controlled feature-read integration; simulated availability; training not audited; no accuracy claim",
                   model="HistGradientBoostingRegressor" if with_model else None,
                   sklearn_version=version, training_rows=ntrain,
                   fit_at=stamp(FIT_AT), feature_names=list(FEATURE_NAMES),
                   selected_cutoffs=[stamp(c) for c in cutoffs], excluded_candidates=excluded,
                   cases=len(results), matched=sum(r["expected"] == r["actual"] for r in results),
                   counts={s: sum(r["actual"] == s for r in results) for s in ("PASS", "BLOCK", "UNVERIFIED")},
                   predictions=sum(r["predicted"] is not None for r in results), results=results)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--archive", type=Path)
    src.add_argument("--synthetic", action="store_true")
    parser.add_argument("--no-model", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = synthetic_rows() if args.synthetic else read_archive(args.archive)
    summary = run(rows, args.out, synthetic=args.synthetic, with_model=not args.no_model)
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
