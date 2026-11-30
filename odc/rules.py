"""Reference catalog for emitted v0.5 diagnostics (not the execution engine)."""

AUDIT_RULES = {
    "INVALID_EVIDENCE_ID": {
        "status": "BLOCK",
        "description": "Registry row has no valid evidence ID.",
        "remedy": "Use a unique nonempty ID within the UTF-8 limit."
    },
    "DUPLICATE_EVIDENCE_ID": {
        "status": "BLOCK",
        "description": "Identical registry rows repeat an ID.",
        "remedy": "Keep one record for each exact ID."
    },
    "CONFLICTING_ID": {
        "status": "BLOCK",
        "description": "Different records share an ID.",
        "remedy": "Give different versions distinct IDs; reconcile the registry."
    },
    "INVALID_VERSION_KEY": {
        "status": "BLOCK",
        "description": "Registry version tuple is incomplete or malformed.",
        "remedy": "Supply source, entity, feature and version."
    },
    "DUPLICATE_VERSION_KEY": {
        "status": "BLOCK",
        "description": "Two IDs declare the same version tuple.",
        "remedy": "Deduplicate or assign genuinely distinct version identities."
    },
    "INVALID_DECISION_ID": {
        "status": "BLOCK",
        "description": "Decision ID is missing or invalid.",
        "remedy": "Assign a valid unique decision ID."
    },
    "DUPLICATE_DECISION": {
        "status": "BLOCK",
        "description": "A decision ID is repeated.",
        "remedy": "Use distinct IDs for separate decisions."
    },
    "INVALID_DECISION_TIME": {
        "status": "BLOCK",
        "description": "Decision cutoff has invalid or missing timestamp.",
        "remedy": "Supply explicit RFC3339 seconds and offset."
    },
    "INVALID_EVIDENCE_REFS": {
        "status": "BLOCK",
        "description": "Decision reference list is malformed, empty, oversized or duplicated.",
        "remedy": "List exact unique evidence IDs within the limit."
    },
    "DECISION_MODE_UNVERIFIED": {
        "status": "UNVERIFIED",
        "description": "Decision mode is unsupported or absent.",
        "remedy": "Declare OBSERVED_REPLAY or PROVIDER_ASOF as appropriate."
    },
    "LINEAGE_CYCLE": {
        "status": "BLOCK",
        "description": "A referenced lineage path contains a cycle.",
        "remedy": "Correct dependency references to form a DAG."
    },
    "MISSING_EVIDENCE": {
        "status": "BLOCK",
        "description": "A declared evidence reference cannot be resolved.",
        "remedy": "Include the exact referenced record; do not substitute latest."
    },
    "AMBIGUOUS_EVIDENCE": {
        "status": "BLOCK",
        "description": "A referenced ID or version key is ambiguous or malformed.",
        "remedy": "Resolve registry key violations first."
    },
    "INVALID_EVENT_TIME": {
        "status": "BLOCK",
        "description": "Present event_time has invalid timestamp syntax or range.",
        "remedy": "Correct the timestamp; do not guess an offset."
    },
    "INVALID_PUBLISHED_AT": {
        "status": "BLOCK",
        "description": "Present published_at has invalid timestamp syntax or range.",
        "remedy": "Correct the timestamp; do not guess an offset."
    },
    "INVALID_RECEIVED_AT": {
        "status": "BLOCK",
        "description": "Present received_at has invalid timestamp syntax or range.",
        "remedy": "Correct the timestamp; do not guess an offset."
    },
    "INVALID_AVAILABLE_AT": {
        "status": "BLOCK",
        "description": "Present available_at has invalid timestamp syntax or range.",
        "remedy": "Correct the timestamp; do not guess an offset."
    },
    "UNKNOWN_USAGE": {
        "status": "UNVERIFIED",
        "description": "Observation, schedule or forecast semantics are unknown.",
        "remedy": "Declare usage based on the actual data semantics."
    },
    "FUTURE_OBSERVATION": {
        "status": "BLOCK",
        "description": "A declared completed observation occurs after cutoff.",
        "remedy": "Use an observation completed by cutoff."
    },
    "UNKNOWN_EVENT_TIME": {
        "status": "UNVERIFIED",
        "description": "Observation has no valid event time.",
        "remedy": "Record the completed observation time."
    },
    "UNSUPPORTED_PRECISION": {
        "status": "UNVERIFIED",
        "description": "Precision is outside the supported exact-point or provider-minute model.",
        "remedy": "Supply supported precision only if justified."
    },
    "INVALID_MINUTE_BOUNDARY": {
        "status": "BLOCK",
        "description": "Minute proxy starts at a nonzero second or fraction.",
        "remedy": "Use the actual minute boundary, not rounded invented metadata."
    },
    "WITHIN_PUBLICATION_MINUTE": {
        "status": "UNVERIFIED",
        "description": "Cutoff lies inside a half-open publication minute.",
        "remedy": "Use a justified exact timestamp or a later cutoff."
    },
    "AVAILABILITY_UNVERIFIED": {
        "status": "UNVERIFIED",
        "description": "Availability provenance is not supported or missing.",
        "remedy": "Declare the actual availability evidence kind."
    },
    "MISSING_LOCAL_AVAILABILITY": {
        "status": "UNVERIFIED",
        "description": "OBSERVED lacks valid local receipt or availability.",
        "remedy": "Capture both local receipt and consumer availability."
    },
    "NO_LOCAL_RECEIPT": {
        "status": "UNVERIFIED",
        "description": "A provider proxy is used outside PROVIDER_ASOF mode.",
        "remedy": "Use local capture evidence or explicitly choose provider-as-of."
    },
    "MISSING_PUBLICATION_TIME": {
        "status": "UNVERIFIED",
        "description": "Provider proxy lacks valid publication time.",
        "remedy": "Supply the documented provider publication timestamp."
    },
    "PUBLICATION_PROXY_MISMATCH": {
        "status": "UNVERIFIED",
        "description": "Provider proxy availability differs from its publication time.",
        "remedy": "Reconcile the proxy; use actual observation evidence if available."
    },
    "UNKNOWN_AVAILABILITY": {
        "status": "UNVERIFIED",
        "description": "No valid consumer availability timestamp.",
        "remedy": "Record when the exact version could be read."
    },
    "LATE_PUBLISHED_AT": {
        "status": "BLOCK",
        "description": "published_at is after decision cutoff.",
        "remedy": "Use only versions known by cutoff; do not backdate."
    },
    "LATE_RECEIVED_AT": {
        "status": "BLOCK",
        "description": "received_at is after decision cutoff.",
        "remedy": "Use only versions known by cutoff; do not backdate."
    },
    "LATE_AVAILABLE_AT": {
        "status": "BLOCK",
        "description": "available_at is after decision cutoff.",
        "remedy": "Use only versions known by cutoff; do not backdate."
    },
    "TIME_ORDER_VIOLATION": {
        "status": "BLOCK",
        "description": "Declared publication, receipt or availability order is inconsistent.",
        "remedy": "Check timestamps and their provenance."
    },
    "OBSERVATION_BEFORE_EVENT": {
        "status": "BLOCK",
        "description": "Observation was declared known before completion.",
        "remedy": "Use observation completion time and genuine availability."
    },
    "OBSERVATION_TIME_ORDER_UNVERIFIED": {
        "status": "UNVERIFIED",
        "description": "A supported minute interval overlaps observation completion.",
        "remedy": "Obtain finer evidence or keep uncertainty."
    },
    "MISSING_SOURCE_REF": {
        "status": "UNVERIFIED",
        "description": "No nonempty source reference is declared.",
        "remedy": "Identify the exact source artifact or capture."
    },
    "MISSING_VALUE": {
        "status": "BLOCK",
        "description": "The required value key is absent.",
        "remedy": "Provide the actual JSON value, including null if that is the value."
    },
    "MISSING_LINEAGE": {
        "status": "UNVERIFIED",
        "description": "The parents key is absent.",
        "remedy": "Declare actual dependencies; empty list only for a root."
    },
    "INVALID_LINEAGE": {
        "status": "BLOCK",
        "description": "Parents is malformed, null, oversized or duplicated.",
        "remedy": "Use a valid unique ID list."
    },
    "DERIVED_BEFORE_PARENT": {
        "status": "BLOCK",
        "description": "Parent availability is definitely later than child availability.",
        "remedy": "Correct lineage or child availability."
    },
    "LINEAGE_TIME_ORDER_UNVERIFIED": {
        "status": "UNVERIFIED",
        "description": "Supported parent and child time intervals do not establish ordering.",
        "remedy": "Use finer timing evidence or keep uncertainty."
    },
    "NO_DECISIONS": {
        "status": "UNVERIFIED",
        "description": "No decisions were supplied.",
        "remedy": "Declare at least one decision and its exact inputs."
    }
}

SPLIT_RULES = {
    "FIT_AFTER_TEST_START": {
        "status": "BLOCK",
        "description": "Fit occurs after declared test start.",
        "remedy": "Fit before or at the test boundary."
    },
    "DUPLICATE_ID": {
        "status": "BLOCK",
        "description": "A train or test list repeats a sample ID.",
        "remedy": "Deduplicate memberships."
    },
    "TEST_BEFORE_START": {
        "status": "BLOCK",
        "description": "A test sample precedes test start.",
        "remedy": "Correct the test membership or boundary."
    },
    "LATE_TRAIN_LABEL": {
        "status": "BLOCK",
        "description": "A training label is available only after fit.",
        "remedy": "Exclude labels unavailable at fit."
    },
    "TRAIN_AFTER_FIT": {
        "status": "BLOCK",
        "description": "A training sample occurs after fit.",
        "remedy": "Use only samples available at fit."
    },
    "LABEL_BEFORE_SAMPLE": {
        "status": "BLOCK",
        "description": "Label availability precedes the training sample.",
        "remedy": "Check the declared label availability and sample time."
    },
    "EMBARGO_VIOLATION": {
        "status": "BLOCK",
        "description": "Train sample or label violates declared embargo before test start.",
        "remedy": "Apply the declared gap to sample and label availability."
    },
    "SPLIT_ID_OVERLAP": {
        "status": "BLOCK",
        "description": "An ID occurs in both train and test.",
        "remedy": "Separate sample memberships."
    },
    "SPLIT_GROUP_OVERLAP": {
        "status": "BLOCK",
        "description": "A group occurs in both partitions under the fixed disjoint-group policy.",
        "remedy": "Use disjoint groups when this policy applies."
    },
    "INVALID_OR_INCOMPLETE_MANIFEST": {
        "status": "UNVERIFIED",
        "description": "Manifest metadata is missing or invalid; known violations still dominate.",
        "remedy": "Supply valid chronology, memberships, groups, labels and embargo."
    }
}
