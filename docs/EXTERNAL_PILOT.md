# External pilot: try Open Decision Core without the author

**Version note:** v0.5 is under development; this protocol pins the prior source snapshot until the new tag and site are published. Do not mix policies.

**Goal:** Find out whether the tool helps a real ML or data workflow, not whether
you can reproduce our handpicked demo. Allow about 10–20 minutes. Python 3.10+
is enough; no API key, account or mandatory dependency. No private data is needed.

## 1. Reproduce (record the commit)

    git clone https://github.com/Shaulska/open-decision-core.git
    cd open-decision-core
    git checkout 0dd88180abfc85f1c7e57e6957db08b4d4f46405  # frozen v0.4.0 source; use matching receipts
    git rev-parse HEAD
    python -m odc audit examples/timely.json
    python -m odc replay examples/demo.json timely -o replay.json
    python -m odc verify-export replay.json

Expected: audit PASS, replay PASS, verification true. Run negative examples
independently: future-revision.json exits 2 (BLOCK), unknown.json exits 3
(UNVERIFIED). Operational errors exit 4. Verification exit 0 only confirms a
matching receipt, including BLOCK/UNVERIFIED.

## 2. Your own case

Copy examples/timely.json to a private local file. Use your own non-sensitive
or synthetic record for one completed event and two exact versions. Give them
distinct IDs and version strings, source_ref, explicit UTC-offset timestamps
and parents. Set available_at to when your decision consumer can read that
version; if actual local receipt is unknown, keep received_at null and use the
appropriate mode. Declare the cutoff and exact ID in evidence_ids. Decide
the expected verdict before running the audit.

Try the first version, then the second version with a known later availability.
If you can, omit local receipt metadata or create a derived record with the late
parent. Run the audit, export and verify. Do not invent metadata to obtain PASS.
See [contract](CONTRACT.md); the tool cannot establish hidden or false lineage.

## 3. Feedback (optional, public only with consent)

Use [GitHub issues](https://github.com/Shaulska/open-decision-core/issues/new)
or report privately to the maintainer. Share only redacted/synthetic examples;
do not publish credentials, customer data or private timestamps. Please record:

- OS, Python version and commit; time to first audit.
- Your workflow and how you know exact versions/availability at the consumer.
- Your expected verdict, actual verdict, and any unexpected finding.
- What was hard: producer metadata, docs, CLI, export, integration?
- Did any finding help you identify an issue? Would you use it for a second run?
- Which single change would make it usable in your own workflow?

There is no telemetry. A successful pilot is not proof of sustained adoption.
The maintainer should record external feedback only if actually received and
distinguish unaided external execution from author-side demonstration.
