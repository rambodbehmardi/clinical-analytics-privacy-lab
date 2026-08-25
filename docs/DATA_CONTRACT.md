# Data Contract

## Raw resources

Table: `raw_resources`

| Field | Type | Contract |
|---|---|---|
| `resource_id` | text | unique, visibly synthetic identifier |
| `resource_type` | text | Patient, Encounter, or Procedure |
| `payload_json` | text | valid JSON object matching the declared type |
| `source_batch` | text | deterministic synthetic batch label |
| `ingested_at` | text | ISO-8601 UTC timestamp |

Raw JSON is retained only inside the local database and is never exported as a public artifact.

## Patient staging

Table: `stg_patients`

| Field | Type | Contract |
|---|---|---|
| `patient_id` | text | unique synthetic patient identifier |
| `centre_id` | text | one of the generated centre codes |
| `region` | text | broad generated region |
| `age_band` | text | `0-17`, `18-39`, `40-64`, or `65+` |
| `sex` | text | `female`, `male`, or `unknown` |

Exact synthetic birth dates remain in the raw layer and are reduced to broad age bands during staging.

## Procedure staging

Table: `stg_procedures`

| Field | Type | Contract |
|---|---|---|
| `procedure_id` | text | unique synthetic procedure identifier |
| `patient_id` | text | required reference to patient staging |
| `centre_id` | text | generated centre code |
| `procedure_code` | text | generated category code |
| `event_date` | text | ISO calendar date |

## Public mart

Table: `mart_procedure_counts`

Grain: `centre_id + region + age_band + procedure_code`.

| Field | Type | Contract |
|---|---|---|
| `cell_key` | text | stable hash of the grain |
| dimensions | text | generated, non-identifying categories |
| `released_patient_count` | integer or null | present only when distinct patients are at least `k` |
| `released_procedure_count` | integer or null | present only when the cell is released |
| `suppressed` | integer | `1` for suppressed, otherwise `0` |
| `k_threshold` | integer | configured threshold used for the decision |

## Privacy audit

Table: `privacy_audit`

The audit records `cell_key`, rule name, threshold, decision, and evaluation time. It deliberately omits the hidden pre-suppression count.

## Versioning

The current contract version is `1`. A breaking field or grain change requires a new contract version and updated tests.
