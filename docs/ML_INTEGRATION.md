> Recorded results refer to v0.4 CI. v0.5 is a development branch; rerun this protocol for new receipts.

# Controlled ML integration pilot (v0.4.0)

This is an independently sourced dataset and a new ODC integration, not an
independent external adoption or a faithful reproduction of every upstream
scikit-learn example operation. Inspired by [Lagged features for time series
forecasting, scikit-learn 1.7.2](https://scikit-learn.org/1.7/auto_examples/applications/plot_time_series_lagged_features.html)
(BSD-3-Clause example; ODC implements its own exact-hour lookup and producer).

## Source and reproducibility

Fanaee-T, H. & Gama, J., Bike Sharing [Dataset], UCI Machine Learning
Repository, DOI [10.24432/C5W894](https://doi.org/10.24432/C5W894),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
[Dataset card](https://archive.ics.uci.edu/dataset/275/bike-sharing-dataset).
The official archive is downloaded only for the optional pilot, not included
in the project. Output examples contain transformed/selected factual counts.
The pinned SHA-256 of the extracted hour.csv is
e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f.
A changed file fails closed. Hash is a pin, not authentication of collection.

Use Python 3.12 for the optional model environment; the core retains no runtime dependencies.

    python -m pip install scikit-learn==1.7.2 numpy==2.2.6 scipy==1.15.3 joblib==1.5.2 threadpoolctl==3.6.0
    curl --fail --location 'https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip' -o bike.zip
    python -m examples.ml_lagged --archive bike.zip --out pilot-uci
    for file in pilot-uci/*-late-parent.json; do python -m odc verify-export "$file"; done

The last command succeeds for a reproducible BLOCK. It is not an audit PASS.
No network or model dependency for the test-only path:

    python -m examples.ml_lagged --synthetic --no-model --out pilot-synthetic
    python -m unittest discover -s tests -v

## Contract and integration boundary

The source has historical counts, not historical receipt timestamps or version
history. January 2011 hours are interpreted as a fixed UTC-05:00 experimental
clock, with a completed hour's count observed at its end. Simulate instantaneous
capture of timely counts; simulate delayed versions 30 minutes after cutoff or
missing receipt metadata. All bundles explicitly identify the simulated timing.
No claim that UCI had these exact versions, clocks or capture times in 2011.

A producer selects exact hourly rows for lags 1, 2, 3 and 24, skipping no
missing hours: unavailable exact lags exclude the candidate before the audit, rather than silently substituting another hour or zero. A missing lag in a selected case still fails. The same producer calculates a
three-hour trailing mean and emits the actual feature records and parent IDs.
The model vector is read from those registered feature records; no future
target, weather or target components are included. ODC runs before predict.
An example policy withholds both BLOCK and UNVERIFIED. It is not a general
Decision Policy implementation or action authorization.

HistGradientBoostingRegressor fits on complete lag vectors with target hours
ending no later than 2011-01-21 00:00; training is explicitly outside this audit
scope. The experiment uses the first three complete noon forecast cutoffs in Jan 25–31, 2011 and five paired scenarios per cutoff. Eligibility requires the target hour and all exact lag hours to be present; only row membership, not counts or audit outcomes, determines selection. The summary records selected cutoffs and all incomplete candidate dates. The initial attempt at fixed Jan 25–27 cutoffs failed because at least one target hour was absent; the revised completeness rule was recorded before the second run, not an untouched holdout. All five use exactly the same numeric
feature vector. The model is merely an integration consumer; no accuracy
comparison, backtest result or calibrated decision risk is reported.

| Scenario | Intervention | Expected |
|---|---|---|
| timely | original versions, simulated timely receipt | PASS |
| old-version | unused identical late revision exists | PASS |
| late-version | same value from a delayed version, feature ready late | BLOCK |
| late-parent | delayed version, feature falsely declared ready at cutoff | BLOCK |
| unknown-receipt | missing local receipt/availability on required source | UNVERIFIED |

Predeclared expected counts: 15 controlled paired cases, 6 PASS, 6 BLOCK,
3 UNVERIFIED. Not 15 independent observations. The CI workflow fails on
any mismatch and saves per-case exact bundles/receipts plus a summary with
findings, cutoff, availability, parents, model version and fit scope.
Example-side diagnostic context is supplementary, not a signed receipt.
The workflow also removes the downloaded source and verifies all 15
exported UCI artifacts using only their bundles and receipts.
Recorded real-data run: [46269558714](https://github.com/Shaulska/open-decision-core/actions/runs/46269558714), 384 training rows, 15/15 expected verdicts and verified exports, 6 predictions and 9 withheld. The three selected dates were January 25, 26 and 29; January 27–28 were incomplete. No predictive accuracy or historical capture claim.

## Next

See the [controlled comparison](RESEARCH_BENCHMARK.md) for direct baselines, late train labels and additional regression challenges. No claim about hidden lineage, actual historical data consumption,
future performance or independent developer feedback.
