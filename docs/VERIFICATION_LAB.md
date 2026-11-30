# Verification Lab (v0.5 development)

This phase addresses the second automated review's targeted testing gaps (D-05)
and full-budget stress acceptance (D-04). It is not the planned Research Lab
module, an independent security audit, or a population-level reliability claim.

## Rule catalog

[Diagnostic catalog](RULES.md): 42 audit codes and 10 split codes. Each has
a semantic fixture asserting the bundle verdict and the exact emitted code
(and audit severity); a separate static inventory checks emitter coverage.
The semantic suite also tests equality, invalid decisions alongside valid
ones, operational caps, unknown offsets, embargo bounds and 40 seeded DAGs
for cutoff monotonicity, common time-shift/time-zone invariance and unused-row
invariance. This is a deterministic regression suite, not independent data.

## Targeted mutations

The 24 hand-picked source mutations in the second AI review are reproduced
in examples/targeted_mutation.py. No arbitrary percentage target or tool-wide
mutation score is implied. M10 is equivalent under the current contract:
minute_publication requires received_at missing/null; the parsed times map
only contains fields with non-null values, so the modified condition is
never evaluated for received_at with minute_proxy true. Run it, document its
survival as equivalent and exclude it from the non-equivalent denominator.
All 23 other mutations must be killed by semantic tests, not the static
source inventory or hash comparison against modified source code.
A missing/duplicate source target, compilation failure or test runner failure
is an infrastructure failure, not a killed mutant. The report records exact
mutations and failing tests. These are curated regression challenges, not a
representative mutation sample. General-purpose mutation testing is future work.

## Full-budget stress

The Linux-only check runs 1000 invalid records x 100 decisions (100,000
visits) with the real output budgets and a 256 MiB address-space limit.
Assert BLOCK, full counters (700,000 BLOCK, 400,100 UNVERIFIED), explicit
omission, receipt verification, serialized receipt <=10 MiB and peak RSS
<=256 MiB. This adversarial pattern is the scaled review case; it is not
a general proof of memory safety for every admissible SDK object. Hard
limits still fail closed. No change to the policy or receipt format here.

## Reproduce

```sh
python -m unittest discover -s tests -v
python -m examples.targeted_mutation --out verification/mutation.json
# Linux
python -m examples.verification_stress
```

The dedicated CI job saves observed results. Results are only established
after a successful run; previous v0.4 review reported 10/24 killed.

## Recorded CI result — 2026-11-30

[Tested commit `6312af5ea874f9b9de938b4344d957e70e2c7464`](https://github.com/Shaulska/open-decision-core/commit/6312af5ea874f9b9de938b4344d957e70e2c7464); [Verification Lab run 46373330435](https://github.com/Shaulska/open-decision-core/actions/runs/46373330435).

- 59 semantic tests per mutation run; 145 offline tests on Python 3.10–3.14.
- All 24 original mutation targets executed: 23 killed, 1 equivalent (M10), 0 non-equivalent survivors. No claim of a general mutation score. The historical review found 10 killed and 14 surviving on v0.4; the suites are different and curated.
- Full-budget stress: 100,000 visits, BLOCK, 700,000 blocking and 400,100 unverified findings counted; 10,000 retained, 1,251,613 serialized receipt bytes, 28,020 KiB peak RSS under a 268,435,456-byte address-space limit; audit 1.299 seconds; recomputation verified. Single hosted Linux run, not an upper bound on every possible workload.
- The prior pinned UCI pilot, controlled comparison, clean wheel installs and 48 browser exports also passed at the tested commit. No engine or receipt-policy changes in this phase.

The full mutation and stress JSON reports are available as the run's verification-lab artifact (retention-limited); the maintainer retains a separate archival copy.
