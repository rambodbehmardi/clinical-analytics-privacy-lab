# Optional Distributed Reference Path

This container path separates the same synthetic flow across five components:

1. Dagster generates and loads FHIR-like JSON into MongoDB.
2. Dagster reduces the raw documents into typed Postgres source tables.
3. dbt builds tested staging models and the k-suppressed public mart.
4. Dagster publishes only the public mart to ClickHouse.
5. ClickHouse exposes aggregate rows only.

Generate local runtime credentials, start the services, open `http://localhost:3000`,
and materialize all assets:

```bash
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export CLICKHOUSE_PASSWORD="$(openssl rand -hex 24)"
docker compose up --build
```

All configured users, records, codes, and thresholds are local synthetic defaults;
credentials are supplied only at runtime. The container path is an architecture
reference, not a production security design. The SQLite path remains the default
test gate.
