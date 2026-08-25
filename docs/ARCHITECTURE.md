# Architecture

## Fast path

The tested path is a single-process SQLite pipeline with explicit boundaries:

1. `synthetic.py` emits deterministic FHIR-like dictionaries.
2. `pipeline.py` writes each resource as raw JSON without reshaping it.
3. Patient and Procedure resources become typed staging rows.
4. `quality.py` runs blocking checks and stores their results.
5. `privacy.py` groups staged procedures and enforces k-anonymity.
6. Only released or safely suppressed mart rows are exported.

SQLite is chosen for a fast, dependency-light proof. It makes the contract and privacy logic easy to inspect and test; it is not a scale claim.

## Optional distributed path

```mermaid
flowchart LR
    D["Dagster"] --> G["Synthetic generator"]
    G --> M["MongoDB raw JSON"]
    M --> P["Postgres raw tables"]
    P --> B["dbt staging and mart"]
    B --> C["ClickHouse public mart"]
    D --> M
    D --> P
    D --> B
    D --> C
```

The optional path uses:

- MongoDB for raw JSON resources;
- Postgres for typed source tables and dbt models;
- dbt tests for keys, relationships, and accepted values;
- Dagster for asset ordering and materialization;
- ClickHouse for the final privacy-safe aggregate.

The optional path mirrors the fast-path privacy rule but is not part of the default test gate. Its purpose is to expose component boundaries and deployment trade-offs without hiding the runnable core behind infrastructure.

## Failure behavior

- Invalid raw JSON stops staging.
- Missing required fields fail the quality gate.
- Orphan procedures fail the quality gate.
- Invalid dates fail the quality gate.
- Any released cell below `k` fails the privacy audit.
- Any suppressed cell with a published count fails the privacy audit.
- Public export occurs only after every gate passes.
