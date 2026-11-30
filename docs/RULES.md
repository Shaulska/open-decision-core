# Diagnostic catalog — v0.5 development

Each code has a semantic regression fixture in `tests/test_rule_catalog.py`. The catalog describes emitted findings, not an alternative execution engine. Counts include omitted findings; a code may occur more than once. A BLOCK dominates UNVERIFIED; invalid input and resource-limit errors are operational failures, not diagnostic codes. The split manifest has a fixed disjoint-group policy and a separate verdict. Invalid timestamps are malformed declarations (BLOCK), not unknown instants. Missing timestamps can be UNVERIFIED. Provider minutes describe intervals, not actual local receipt.

## Audit codes (42)

| Code | Severity | Meaning | Next step |
|---|---|---|---|
| `INVALID_EVIDENCE_ID` | BLOCK | Registry row has no valid evidence ID. | Use a unique nonempty ID within the UTF-8 limit. |
| `DUPLICATE_EVIDENCE_ID` | BLOCK | Identical registry rows repeat an ID. | Keep one record for each exact ID. |
| `CONFLICTING_ID` | BLOCK | Different records share an ID. | Give different versions distinct IDs; reconcile the registry. |
| `INVALID_VERSION_KEY` | BLOCK | Registry version tuple is incomplete or malformed. | Supply source, entity, feature and version. |
| `DUPLICATE_VERSION_KEY` | BLOCK | Two IDs declare the same version tuple. | Deduplicate or assign genuinely distinct version identities. |
| `INVALID_DECISION_ID` | BLOCK | Decision ID is missing or invalid. | Assign a valid unique decision ID. |
| `DUPLICATE_DECISION` | BLOCK | A decision ID is repeated. | Use distinct IDs for separate decisions. |
| `INVALID_DECISION_TIME` | BLOCK | Decision cutoff has invalid or missing timestamp. | Supply explicit RFC3339 seconds and offset. |
| `INVALID_EVIDENCE_REFS` | BLOCK | Decision reference list is malformed, empty, oversized or duplicated. | List exact unique evidence IDs within the limit. |
| `DECISION_MODE_UNVERIFIED` | UNVERIFIED | Decision mode is unsupported or absent. | Declare OBSERVED_REPLAY or PROVIDER_ASOF as appropriate. |
| `LINEAGE_CYCLE` | BLOCK | A referenced lineage path contains a cycle. | Correct dependency references to form a DAG. |
| `MISSING_EVIDENCE` | BLOCK | A declared evidence reference cannot be resolved. | Include the exact referenced record; do not substitute latest. |
| `AMBIGUOUS_EVIDENCE` | BLOCK | A referenced ID or version key is ambiguous or malformed. | Resolve registry key violations first. |
| `INVALID_EVENT_TIME` | BLOCK | Present event_time has invalid timestamp syntax or range. | Correct the timestamp; do not guess an offset. |
| `INVALID_PUBLISHED_AT` | BLOCK | Present published_at has invalid timestamp syntax or range. | Correct the timestamp; do not guess an offset. |
| `INVALID_RECEIVED_AT` | BLOCK | Present received_at has invalid timestamp syntax or range. | Correct the timestamp; do not guess an offset. |
| `INVALID_AVAILABLE_AT` | BLOCK | Present available_at has invalid timestamp syntax or range. | Correct the timestamp; do not guess an offset. |
| `UNKNOWN_USAGE` | UNVERIFIED | Observation, schedule or forecast semantics are unknown. | Declare usage based on the actual data semantics. |
| `FUTURE_OBSERVATION` | BLOCK | A declared completed observation occurs after cutoff. | Use an observation completed by cutoff. |
| `UNKNOWN_EVENT_TIME` | UNVERIFIED | Observation has no valid event time. | Record the completed observation time. |
| `UNSUPPORTED_PRECISION` | UNVERIFIED | Precision is outside the supported exact-point or provider-minute model. | Supply supported precision only if justified. |
| `INVALID_MINUTE_BOUNDARY` | BLOCK | Minute proxy starts at a nonzero second or fraction. | Use the actual minute boundary, not rounded invented metadata. |
| `WITHIN_PUBLICATION_MINUTE` | UNVERIFIED | Cutoff lies inside a half-open publication minute. | Use a justified exact timestamp or a later cutoff. |
| `AVAILABILITY_UNVERIFIED` | UNVERIFIED | Availability provenance is not supported or missing. | Declare the actual availability evidence kind. |
| `MISSING_LOCAL_AVAILABILITY` | UNVERIFIED | OBSERVED lacks valid local receipt or availability. | Capture both local receipt and consumer availability. |
| `NO_LOCAL_RECEIPT` | UNVERIFIED | A provider proxy is used outside PROVIDER_ASOF mode. | Use local capture evidence or explicitly choose provider-as-of. |
| `MISSING_PUBLICATION_TIME` | UNVERIFIED | Provider proxy lacks valid publication time. | Supply the documented provider publication timestamp. |
| `PUBLICATION_PROXY_MISMATCH` | UNVERIFIED | Provider proxy availability differs from its publication time. | Reconcile the proxy; use actual observation evidence if available. |
| `UNKNOWN_AVAILABILITY` | UNVERIFIED | No valid consumer availability timestamp. | Record when the exact version could be read. |
| `LATE_PUBLISHED_AT` | BLOCK | published_at is after decision cutoff. | Use only versions known by cutoff; do not backdate. |
| `LATE_RECEIVED_AT` | BLOCK | received_at is after decision cutoff. | Use only versions known by cutoff; do not backdate. |
| `LATE_AVAILABLE_AT` | BLOCK | available_at is after decision cutoff. | Use only versions known by cutoff; do not backdate. |
| `TIME_ORDER_VIOLATION` | BLOCK | Declared publication, receipt or availability order is inconsistent. | Check timestamps and their provenance. |
| `OBSERVATION_BEFORE_EVENT` | BLOCK | Observation was declared known before completion. | Use observation completion time and genuine availability. |
| `OBSERVATION_TIME_ORDER_UNVERIFIED` | UNVERIFIED | A supported minute interval overlaps observation completion. | Obtain finer evidence or keep uncertainty. |
| `MISSING_SOURCE_REF` | UNVERIFIED | No nonempty source reference is declared. | Identify the exact source artifact or capture. |
| `MISSING_VALUE` | BLOCK | The required value key is absent. | Provide the actual JSON value, including null if that is the value. |
| `MISSING_LINEAGE` | UNVERIFIED | The parents key is absent. | Declare actual dependencies; empty list only for a root. |
| `INVALID_LINEAGE` | BLOCK | Parents is malformed, null, oversized or duplicated. | Use a valid unique ID list. |
| `DERIVED_BEFORE_PARENT` | BLOCK | Parent availability is definitely later than child availability. | Correct lineage or child availability. |
| `LINEAGE_TIME_ORDER_UNVERIFIED` | UNVERIFIED | Supported parent and child time intervals do not establish ordering. | Use finer timing evidence or keep uncertainty. |
| `NO_DECISIONS` | UNVERIFIED | No decisions were supplied. | Declare at least one decision and its exact inputs. |

## Split codes (10)

| Code | Severity | Meaning | Next step |
|---|---|---|---|
| `FIT_AFTER_TEST_START` | BLOCK | Fit occurs after declared test start. | Fit before or at the test boundary. |
| `DUPLICATE_ID` | BLOCK | A train or test list repeats a sample ID. | Deduplicate memberships. |
| `TEST_BEFORE_START` | BLOCK | A test sample precedes test start. | Correct the test membership or boundary. |
| `LATE_TRAIN_LABEL` | BLOCK | A training label is available only after fit. | Exclude labels unavailable at fit. |
| `TRAIN_AFTER_FIT` | BLOCK | A training sample occurs after fit. | Use only samples available at fit. |
| `LABEL_BEFORE_SAMPLE` | BLOCK | Label availability precedes the training sample. | Check the declared label availability and sample time. |
| `EMBARGO_VIOLATION` | BLOCK | Train sample or label violates declared embargo before test start. | Apply the declared gap to sample and label availability. |
| `SPLIT_ID_OVERLAP` | BLOCK | An ID occurs in both train and test. | Separate sample memberships. |
| `SPLIT_GROUP_OVERLAP` | BLOCK | A group occurs in both partitions under the fixed disjoint-group policy. | Use disjoint groups when this policy applies. |
| `INVALID_OR_INCOMPLETE_MANIFEST` | UNVERIFIED | Manifest metadata is missing or invalid; known violations still dominate. | Supply valid chronology, memberships, groups, labels and embargo. |

`INVALID_OR_INCOMPLETE_MANIFEST` can accompany a BLOCK from another split rule. All code meanings apply to declared evidence only; no guarantee of source truth or actual data consumption.
