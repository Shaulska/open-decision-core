# v0.5.0 development — not a published release

First Core Reliability increment after the second automated review of v0.4.0:

- Normalize accepted RFC3339 fractional seconds before parsing; golden receipts across Python 3.10–3.14 in CI.
- Shared strict SDK/CLI loader, bounded depth and integer digits, optional UTF-8 BOM; reject duplicate keys, nonfinite values and lone surrogates.
- Bounded finding samples by count and encoded size, full counters and explicit omitted counts. Never hide BLOCK behind truncation.
- No timestamp comparison against conflicting parents. Clarified global registry checks, missing versus malformed evidence.
- Verify optional replay views. Keep minimal browser export compatibility.
- SPDX packaging metadata; new receipt policy v0.5; regenerated BEA and demo receipts. Frozen v0.4.0 source commit 0dd88180abfc85f1c7e57e6957db08b4d4f46405 remains available for legacy verification.
- No external adoption or independently estimated accuracy claimed. The 24 original targeted mutations, full rule catalog, per-decision verdicts, producer integration, stronger baseline and real vintage research are still next steps. Public tag and Pages deployment are pending.

---

# v0.4.0 — historical experimental Temporal Audit source snapshot

A focused revision after technical feedback, not a production certification.

- Portable replay exports the exact audited scope (selected decision plus complete evidence registry), receipt and diagnostic closure. Verify with `python -m odc verify-export replay.json`; matching a BLOCK or UNVERIFIED is successful verification, not a PASS.
- Every repeated evidence ID blocks, including identical duplicates.
- Shared point/half-open minute comparison rules; explicit missing evidence, lineage, chronology and split constraints.
- New rule identity `temporal-evidence-v0.4`. Use the unchanged v0.3.0 tag to verify older receipts. This is not backward verification by the new engine.
- 24/24 controlled BEA scenarios; instrumented UCI/scikit-learn example with 15/15 expected verdicts and 15 portable receipts (6 inference calls, 9 withheld).
- 39 authored comparison cases (including the 15 UCI cases): event-only 16/39, availability-only 22/39, ODC 39/39. See [methodology and recorded run](RESEARCH_BENCHMARK.md). These are not independent accuracy estimates.
- No runtime dependencies for the core. Model integration is optional and has its own pinned CI environment.
- Updated interactive site and external-pilot instructions.

No verified historical local capture in the UCI case, no audit of model training in that example, no proof of actual consumption, no source authentication, no predictive performance or independent adoption claims. Decision Policy and Research Lab remain planned. Apache-2.0 for original project code and documentation; see NOTICE for data attribution.

Previous release: [v0.3.0](https://github.com/Shaulska/open-decision-core/tree/v0.3.0).
