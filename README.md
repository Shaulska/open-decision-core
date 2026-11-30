# Open Decision Core

**Could you have known it then?**

A local-first toolkit for checking whether the exact evidence versions declared for an ML run or decision were available at its cutoff. It does not prove what the model actually consumed. Open Decision Core audits exact versions, lineage and historical split manifests, then produces deterministic, reproducible receipts.

**v0.5 development — unreleased** · Python 3.10+ · No runtime dependencies · No API keys

[Project website](https://shaulska.github.io/open-decision-core/) · [Local preview](site/index.html) · [Interactive BEA demo](examples/bea/index.html) · [Evidence contract](docs/CONTRACT.md) · [Roadmap](docs/ROADMAP.md)

## Why it matters

An event date is not the date its data became available. A revised value may accidentally enter a historical backtest, even when the original event happened earlier. Open Decision Core makes the version and availability assumptions explicit, and rejects known violations rather than silently using the latest data.

| Verdict | Meaning |
|---|---|
| PASS | No finding under the implemented declared-evidence contract |
| BLOCK | A concrete contract violation |
| UNVERIFIED | Missing, unsupported or insufficiently precise evidence |

## Try it in one minute

Use Python 3.10+ and a checkout of the development branch. For the frozen v0.4.0 source and historical receipts use [commit 0dd8818](https://github.com/Shaulska/open-decision-core/tree/0dd88180abfc85f1c7e57e6957db08b4d4f46405); the v0.4.0 tag was not published. The public website may still show the previous released policy. Use the local preview for this branch.

```sh
git clone https://github.com/Shaulska/open-decision-core.git
cd open-decision-core
git checkout develop/v0.5-core-reliability
```

Run each command independently (the negative examples deliberately return nonzero):

```sh
python -m odc audit examples/timely.json
python -m odc audit examples/future-revision.json  # expected exit 2
python -m odc audit examples/unknown.json          # expected exit 3
python -m odc verify examples/demo.json examples/demo.receipt.json
```

The first three commands demonstrate PASS, BLOCK and UNVERIFIED respectively. Exit codes: 0, 2, 3; malformed input or operational errors return 4. An optional local install is `python -m pip install .` (build tools required).

Python SDK:

```python
from odc import audit, load, verify

bundle = load('examples/timely.json')
receipt = audit(bundle)
assert verify(bundle, receipt)
print(receipt['status'])
```

Portable replay (the original file is not needed for verification):

```sh
python -m odc replay examples/demo.json timely -o replay.json
python -m odc verify-export replay.json
```

Verification success means the receipt is reproducible, even if its audit verdict is BLOCK or UNVERIFIED. The export contains the full evidence registry and the selected decision, not a replay of model execution.

Other commands: `python -m odc report examples/demo.json -o report.html`, and `python -m odc split-check manifest.json`. See the contract for input format. Receipt policy `temporal-evidence-v0.5` is versioned; use the original [v0.4.0 commit](https://github.com/Shaulska/open-decision-core/tree/0dd88180abfc85f1c7e57e6957db08b4d4f46405) or [v0.3.0 tag](https://github.com/Shaulska/open-decision-core/tree/v0.3.0) for matching historical receipts. Findings may be truncated: counts and verdict still include all emitted rule violations, and omitted_findings identifies missing details. Use `odc.load` / `odc.loads` for untrusted JSON bytes; passing a pre-parsed dict cannot detect discarded duplicate keys.

## Real-data case study

Six archived U.S. Bureau of Economic Analysis GDP releases (2024 Q1/Q2), manually transcribed with source links. A fixed matrix of 24 designed scenarios exercises version availability and the absence of historical local-receipt evidence. Results: 12 PASS, 6 BLOCK, 6 UNVERIFIED; all 24 matched expected verdicts. These are correlated controlled cases, not an independent estimate of accuracy.

Open `site/index.html` locally to explore the project and replay cases. The interface selects actual Python-generated receipts, exports the bundle and receipt, and makes no network requests except links you choose to open. It does not run arbitrary audits in the browser.

```sh
python -m odc.benchmark examples/bea/releases.json -o examples/bea/results.json
python -m odc.demo examples/bea/releases.json -o examples/bea/index.html
python site/build.py
python -m unittest discover -s tests -v
```

Read the [methodology and limitations](docs/BEA_BENCHMARK.md).

## Controlled ML integration

[Instrumented lagged-feature pilot](docs/ML_INTEGRATION.md) uses UCI Bike Sharing counts and explicitly simulated version delays. It captures exact feature references at construction, runs ODC before model inference, and exports portable receipts. The optional scikit-learn example has a separate CI workflow; no new core dependencies. Training is outside the audit scope. The recorded v0.4 pinned-data CI run produced 15/15 expected verdicts (6 PASS, 6 BLOCK, 3 UNVERIFIED), six predictions, and 15 independently recomputable exported artifacts. [Run and artifacts](https://github.com/Shaulska/open-decision-core/actions/runs/46269558714).

## Controlled baseline comparison

[Research benchmark](docs/RESEARCH_BENCHMARK.md) compares exact direct event-time and availability checks against the full declared-evidence contract, including split manifests and performance profiles. In the recorded v0.4 run on 39 authored cases, event-only matched 16, availability-only matched 22, and ODC matched 39. All accepted the 12 clean cases; differences were missed violations and unresolved evidence. The 39 include the 15 UCI cases; do not add them as independent observations. [Recorded results](examples/research_results.json) · [CI run](https://github.com/Shaulska/open-decision-core/actions/runs/46273810362). Results are controlled cases, not independent accuracy estimates.

## Ecosystem

| Layer | Status | Purpose |
|---|---|---|
| Temporal Audit | Implemented MVP | Exact-version evidence, cutoff and lineage checks, receipts, split audit |
| Decision Policy | Planned | Empirically evaluate risk, abstention and human review policies |
| Research Lab | Planned | Independent outcome evaluation, calibration and reproducible research |

## Verification Lab (development)

[Diagnostic catalog](docs/RULES.md) · [Semantic fixtures and targeted mutation methodology](docs/VERIFICATION_LAB.md). Every emitted rule has an explicit test; targeted review mutations and full-budget stress are gated separately in CI.

## Trust boundaries

PASS is not proof of source truth, historical existence, predictive accuracy, security or authorization. Provider publication times are proxies, not actual local receipt. Minute-level proxies have conservative interval semantics; unsupported precision is unverified. Hashes detect differences from retained originals, not malicious replacement of both input and receipt. Split checks only inspect declared manifests. Use trusted local inputs; do not expose the preview as an unauthenticated upload endpoint.

## Contributing and release status

[Contributing](CONTRIBUTING.md) · [Security and limitations](SECURITY.md) · [Release audit](docs/RELEASE_AUDIT.md) · [Launch checklist](docs/LAUNCH_CHECKLIST.md)

The project code and original documentation are licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for data attribution. This is an experimental MVP, not a production security guarantee. External adoption and independent validation are not established. Package name remains provisional; not published on PyPI. Want to try your own cutoff? Follow the [10-minute external pilot](docs/EXTERNAL_PILOT.md) and share a reproducible, non-sensitive [GitHub issue](https://github.com/Shaulska/open-decision-core/issues/new). Independent feedback is welcome and not yet established.
