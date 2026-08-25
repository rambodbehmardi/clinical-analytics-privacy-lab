# Clinical Analytics Privacy Lab

An independent, clean-room data engineering lab built entirely with generated records. It demonstrates a small but complete path from FHIR-like JSON resources to validated staging tables, a privacy-safe analytical mart, and a machine-readable privacy audit.

This repository does **not** contain real clinical data, production code, employer material, or client material. It does **not** claim production clinical experience. The generated resource shape is FHIR-like for learning purposes only; it is not a FHIR or OMOP conformance claim, certification, or care-system reference.

## What the fast path proves

- deterministic generation of visibly synthetic Patient, Encounter, and Procedure resources;
- immutable raw JSON storage in SQLite;
- typed patient and procedure staging tables;
- repeatable data-quality gates before mart publication;
- cell-level k-anonymity suppression with hidden suppressed counts;
- a privacy audit that records the decision for every analytical cell;
- a public CSV whose schema contains no row-level person identifier.

The fast path uses only the Python standard library. `pytest` is the sole development dependency.

## Architecture

```mermaid
flowchart LR
    G["Deterministic synthetic generator"] --> R["Raw FHIR-like JSON"]
    R --> S["SQLite staging tables"]
    S --> Q{"Data-quality gates"}
    Q -->|pass| P["k-anonymity policy"]
    Q -->|fail| X["Stop publication"]
    P --> M["Privacy-safe mart"]
    P --> A["Privacy audit"]
    M --> C["Public CSV"]
```

See [Architecture](docs/ARCHITECTURE.md), [Data Contract](docs/DATA_CONTRACT.md), [Public Safety](PUBLIC_SAFETY.md), and [Limitations](docs/LIMITATIONS.md).

## Quick start

Python 3.9 or newer is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
make test
make demo
```

The demo writes these ignored local artifacts:

- `build/clinical_privacy_lab.sqlite`
- `build/public_procedure_counts.csv`
- `build/privacy_audit_summary.json`

Direct command:

```bash
clinical-privacy-lab run \
  --db build/clinical_privacy_lab.sqlite \
  --output build/public_procedure_counts.csv \
  --audit build/privacy_audit_summary.json \
  --patients 240 \
  --seed 2026 \
  --k 5
```

The pipeline exits non-zero if a data-quality or privacy invariant fails.

## Optional distributed reference path

The `compose.yaml` path keeps the same conceptual boundaries while showing how the lab can be separated across MongoDB, Postgres, ClickHouse, dbt, and Dagster:

```bash
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export CLICKHOUSE_PASSWORD="$(openssl rand -hex 24)"
docker compose up --build
```

Open Dagster at `http://localhost:3000`, then materialize the asset chain. This path is intentionally optional; the SQLite path is the tested reference implementation. The container stack remains synthetic and is not presented as a production clinical platform.

## Repository map

```text
src/clinical_privacy_lab/   fast local pipeline
tests/                      deterministic and privacy-focused tests
docs/                       architecture, contract, and limitations
optional_stack/             Dagster bridge and container image
dbt/                        Postgres transformations and tests
scripts/                    repository content guard
.github/workflows/          continuous checks
```

## Evidence policy

Every numeric result in this repository must come from a reproducible run. Benchmarks are intentionally absent until they are measured with a named dataset size and machine profile.

## License

MIT
