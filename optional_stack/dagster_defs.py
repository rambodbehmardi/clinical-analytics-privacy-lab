"""Dagster asset chain for the optional synthetic container path."""

from __future__ import annotations

import os
import subprocess
from typing import Any, Dict, List, Tuple

import clickhouse_connect
import psycopg
from dagster import AssetExecutionContext, Definitions, asset
from pymongo import MongoClient

from clinical_privacy_lab.synthetic import generate_resources


def _setting(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _required_setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"required environment variable is missing: {name}")
    return value


def _postgres_connection() -> psycopg.Connection[Any]:
    return psycopg.connect(
        host=_setting("POSTGRES_HOST", "postgres"),
        port=int(_setting("POSTGRES_PORT", "5432")),
        dbname=_setting("POSTGRES_DATABASE", "synthetic_clinical"),
        user=_setting("POSTGRES_USER", "synthetic_user"),
        password=_required_setting("POSTGRES_PASSWORD"),
    )


def _reference_id(reference: str) -> str:
    return reference.split("/", 1)[1]


def _region(patient: Dict[str, Any]) -> str:
    return next(
        str(item["valueCode"])
        for item in patient["extension"]
        if item["url"] == "urn:synthetic:region"
    )


@asset(group_name="synthetic_platform")
def mongo_raw_resources(context: AssetExecutionContext) -> int:
    patient_count = int(_setting("SYNTHETIC_PATIENT_COUNT", "240"))
    seed = int(_setting("SYNTHETIC_SEED", "2026"))
    resources = generate_resources(patient_count=patient_count, seed=seed)
    client = MongoClient(_setting("MONGO_URI", "mongodb://mongo:27017"))
    collection = client[_setting("MONGO_DATABASE", "synthetic_clinical")]["raw_resources"]
    collection.delete_many({"meta.tag.code": "synthetic-only"})
    collection.insert_many(resources)
    context.log.info("loaded %s synthetic raw resources", len(resources))
    return len(resources)


@asset(group_name="synthetic_platform", deps=[mongo_raw_resources])
def postgres_raw_tables(context: AssetExecutionContext) -> Dict[str, int]:
    client = MongoClient(_setting("MONGO_URI", "mongodb://mongo:27017"))
    collection = client[_setting("MONGO_DATABASE", "synthetic_clinical")]["raw_resources"]
    patients = list(collection.find({"resourceType": "Patient"}, {"_id": 0}))
    procedures = list(collection.find({"resourceType": "Procedure"}, {"_id": 0}))

    patient_rows: List[Tuple[Any, ...]] = []
    for patient in patients:
        birth_year = int(str(patient["birthDate"])[:4])
        patient_rows.append(
            (
                patient["id"],
                _reference_id(patient["managingOrganization"]["reference"]),
                _region(patient),
                birth_year,
                patient["gender"],
            )
        )

    procedure_rows: List[Tuple[Any, ...]] = []
    for procedure in procedures:
        procedure_rows.append(
            (
                procedure["id"],
                _reference_id(procedure["subject"]["reference"]),
                _reference_id(procedure["location"]["reference"]),
                procedure["code"]["coding"][0]["code"],
                str(procedure["performedDateTime"])[:10],
            )
        )

    with _postgres_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("CREATE SCHEMA IF NOT EXISTS raw")
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS raw.patients (
                    patient_id text PRIMARY KEY,
                    centre_id text NOT NULL,
                    region text NOT NULL,
                    birth_year integer NOT NULL,
                    sex text NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS raw.procedures (
                    procedure_id text PRIMARY KEY,
                    patient_id text NOT NULL,
                    centre_id text NOT NULL,
                    procedure_code text NOT NULL,
                    event_date date NOT NULL
                )
                """
            )
            cursor.execute("TRUNCATE raw.procedures, raw.patients")
            cursor.executemany(
                "INSERT INTO raw.patients VALUES (%s, %s, %s, %s, %s)",
                patient_rows,
            )
            cursor.executemany(
                "INSERT INTO raw.procedures VALUES (%s, %s, %s, %s, %s)",
                procedure_rows,
            )

    context.log.info(
        "loaded %s patients and %s procedures into Postgres",
        len(patient_rows),
        len(procedure_rows),
    )
    return {"patients": len(patient_rows), "procedures": len(procedure_rows)}


@asset(group_name="synthetic_platform", deps=[postgres_raw_tables])
def dbt_privacy_models(context: AssetExecutionContext) -> None:
    environment = dict(os.environ)
    environment["K_THRESHOLD"] = _setting("K_THRESHOLD", "5")
    command = [
        "dbt",
        "build",
        "--project-dir",
        "dbt",
        "--profiles-dir",
        "dbt",
        "--target",
        "dev",
    ]
    context.log.info("running dbt build")
    subprocess.run(command, check=True, env=environment)


@asset(group_name="synthetic_platform", deps=[dbt_privacy_models])
def clickhouse_public_mart(context: AssetExecutionContext) -> int:
    with _postgres_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                cell_key, centre_id, region, age_band, procedure_code,
                released_patient_count, released_procedure_count,
                suppressed, k_threshold
            FROM analytics.public_procedure_counts
            ORDER BY centre_id, region, age_band, procedure_code
            """
        ).fetchall()

    client = clickhouse_connect.get_client(
        host=_setting("CLICKHOUSE_HOST", "clickhouse"),
        port=int(_setting("CLICKHOUSE_PORT", "8123")),
        username=_setting("CLICKHOUSE_USER", "synthetic_user"),
        password=_required_setting("CLICKHOUSE_PASSWORD"),
        database=_setting("CLICKHOUSE_DATABASE", "analytics"),
    )
    client.command(
        """
        CREATE TABLE IF NOT EXISTS analytics.public_procedure_counts (
            cell_key String,
            centre_id LowCardinality(String),
            region LowCardinality(String),
            age_band LowCardinality(String),
            procedure_code LowCardinality(String),
            released_patient_count Nullable(UInt64),
            released_procedure_count Nullable(UInt64),
            suppressed UInt8,
            k_threshold UInt16
        ) ENGINE = MergeTree ORDER BY (centre_id, region, age_band, procedure_code)
        """
    )
    client.command("TRUNCATE TABLE analytics.public_procedure_counts")
    client.insert(
        "analytics.public_procedure_counts",
        [tuple(row) for row in rows],
        column_names=[
            "cell_key",
            "centre_id",
            "region",
            "age_band",
            "procedure_code",
            "released_patient_count",
            "released_procedure_count",
            "suppressed",
            "k_threshold",
        ],
    )
    context.log.info("published %s privacy-safe rows to ClickHouse", len(rows))
    return len(rows)


defs = Definitions(
    assets=[
        mongo_raw_resources,
        postgres_raw_tables,
        dbt_privacy_models,
        clickhouse_public_mart,
    ]
)
