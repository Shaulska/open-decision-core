> Recorded results refer to v0.4 CI. v0.5 is a development branch; rerun this protocol for new receipts.

# Controlled comparison (v0.4.0)

## Question and scope

Does checking exact declared versions and ancestry, distinguishing missing evidence
from known violations, provide additional findings compared with two simple
direct-record checks? This is a comparison of contract checks, not predictive
performance, independent adoption, or population-level accuracy.

The expected verdicts in examples/research_manifest.json are authored from the
case construction, not inferred from ODC output. Core rules were already developed
before this experiment; the additional contract cases are regression/challenge
cases, not a genuinely blinded independent holdout. The UCI family reuses the
earlier controlled ML pilot's three complete cutoffs and five interventions.
Its observed counts are real; timing and versions are explicitly simulated.
See [ML integration](ML_INTEGRATION.md) for attribution, source pin, and cutoff
selection history. Case families are dependent and deliberately chosen to exercise
different rules. Do not calculate confidence intervals or extrapolate rates.

## Methods

All methods receive the same exact references and same input. The two baselines
are authored here, not implementations of named third-party products.

- event_only: compare event_time to cutoff for directly referenced observations;
  recognize explicitly scheduled/forecast future events. Missing times are unknown.
- availability_only: compare available_at to cutoff as a point on directly
  referenced records. Missing times are unknown.
- Both direct checks detect missing or ambiguous direct IDs and empty/duplicate
  direct references; neither follows lineage, checks the unused registry,
  applies minute interval or observed/provider mode semantics, nor emits receipts.
- For split manifests both check fit/test and sample chronology and ID overlap;
  availability_only also compares train-label availability to fit. ODC additionally
  enforces the declared disjoint-group and embargo rules. Group disjointness is
  not a universal requirement for forecasting familiar entities.
- ODC: full v0.4 declared-evidence contract; independently verify each bundle
  receipt. Split checks have a separate result, not an evidence receipt.

## Dataset and metrics

15 lagged-feature cases + 18 synthetic contract challenges + 6 synthetic
split manifests = 39 controlled evaluations. Separately, two invalid/over-budget
inputs must raise an operational error and are excluded from the verdict matrix.
For each method report the full expected-vs-actual 3x3 confusion matrix, exact
matches, PASS on known BLOCK, BLOCK on expected PASS, PASS on expected UNVERIFIED,
and UNVERIFIED by expected category. Unknowns are never dropped from denominators.
Break down by family; aggregate counts are descriptive only.

## Reproduce

From repository root, Python 3.10+, no extra packages required:

    python -m examples.research_benchmark --synthetic --out research/synthetic.json
    curl --fail --location 'https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip' -o bike.zip
    python -m examples.research_benchmark --archive bike.zip --profile --out research/uci.json

The output includes the full case inputs, expected and actual labels,
ODC results and manifest digest. Exit 1 on an ODC mismatch, not merely on
baseline differences; operational failures remain errors. The standalone CI
workflow saves both reports and prints the aggregate and performance measurements.

## Performance

Three synthetic DAG profiles: wide (1,000 evidence rows), shared ancestry
(999 children + root), and 100 decisions with 200 shared evidence rows.
Each records three uninstrumented audit times (median), a separate traced
Python-allocation peak, input/receipt sizes and standalone input digest time.
Digest measurement is not an additive decomposition of total runtime.
No service SLO, hardware-independent throughput or production capacity claim.
The contract's traversal and input limits still apply; no cross-cutoff cache
is used. Sorting/graph/serialization isolation is future profiling work.

## Interpretation

Differences are meaningful only under the declared policies of these cases.
Both baselines may be sufficient in a fully instrumented pipeline; ODC cannot
recover undeclared inputs or independently establish timestamps. A reproducible
BLOCK is not PASS. Real external review, independent data collection and
comparisons with named products are outside this experiment.

## Recorded CI result — 2026-11-29

[Run 46273810362](https://github.com/Shaulska/open-decision-core/actions/runs/46273810362), [recorded summary](../examples/research_results.json), commit `47ac38920ebed669c37c0de30ffb1bae07474011`. Python 3.12.16. Both synthetic and pinned UCI runs passed; full reports are in the workflow artifact (retention-limited). Expected labels: 12 PASS, 17 BLOCK, 10 UNVERIFIED. Two additional operational errors were rejected.

| Method | Exact matches / 39 | PASS on known BLOCK / 17 | PASS on expected UNVERIFIED / 10 | BLOCK on expected PASS / 12 |
|---|---:|---:|---:|---:|
| Event only | 16 | 14 | 9 | 0 |
| Availability only | 22 | 9 | 8 | 0 |
| ODC | 39 | 0 | 0 | 0 |

All three accepted the 12 clean cases; the difference in this deliberately constructed suite is missed violations and unacknowledged unknowns, not model accuracy. Availability-only caught eight of seventeen known violations, including direct lateness; ODC's added checks address indirect lineage, minute ambiguity, mode and split constraints. The two baselines are deliberately limited scripts, not representative of all existing tools.

| Profile | Evidence | Decisions | Median audit ms | Traced Python peak bytes |
|---|---:|---:|---:|---:|
| wide | 1000 | 1 | 12.521 | 913332 |
| shared | 1000 | 1 | 14.43 | 925306 |
| many-decisions | 200 | 100 | 176.228 | 472762 |

Single hosted CI run, three repeats per profile. No general latency guarantee. The recorded summary is an observation, not a deterministic performance golden file.
