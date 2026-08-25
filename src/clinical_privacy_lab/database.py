"""SQLite schema and raw-to-staging transformations."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable

from clinical_privacy_lab.synthetic import SYNTHETIC_EPOCH, age_band_for_year


SCHEMA_SQL = """
CREATE TABLE raw_resources (
    resource_id TEXT PRIMARY KEY,
    resource_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    source_batch TEXT NOT NULL,
    ingested_at TEXT NOT NULL
);

CREATE TABLE stg_patients (
    patient_id TEXT PRIMARY KEY,
    centre_id TEXT NOT NULL,
    region TEXT NOT NULL,
    age_band TEXT NOT NULL,
    sex TEXT NOT NULL
);

CREATE TABLE stg_procedures (
    procedure_id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    centre_id TEXT NOT NULL,
    procedure_code TEXT NOT NULL,
    event_date TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES stg_patients(patient_id)
);

CREATE TABLE quality_results (
    check_name TEXT PRIMARY KEY,
    passed INTEGER NOT NULL,
    observed_value TEXT NOT NULL,
    details TEXT NOT NULL
);

CREATE TABLE mart_procedure_counts (
    cell_key TEXT PRIMARY KEY,
    centre_id TEXT NOT NULL,
    region TEXT NOT NULL,
    age_band TEXT NOT NULL,
    procedure_code TEXT NOT NULL,
    released_patient_count INTEGER,
    released_procedure_count INTEGER,
    suppressed INTEGER NOT NULL,
    k_threshold INTEGER NOT NULL
);

CREATE TABLE privacy_audit (
    cell_key TEXT PRIMARY KEY,
    rule_name TEXT NOT NULL,
    k_threshold INTEGER NOT NULL,
    decision TEXT NOT NULL,
    evaluated_at TEXT NOT NULL
);
"""


def connect_database(path: Path) -> sqlite3.Connection:
    """Open a SQLite database with safe local defaults."""

    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA_SQL)
    connection.commit()


def load_raw_resources(
    connection: sqlite3.Connection,
    resources: Iterable[Dict[str, Any]],
    source_batch: str,
) -> int:
    rows = [
        (
            str(resource["id"]),
            str(resource["resourceType"]),
            json.dumps(resource, sort_keys=True, separators=(",", ":")),
            source_batch,
            SYNTHETIC_EPOCH,
        )
        for resource in resources
    ]
    connection.executemany(
        """
        INSERT INTO raw_resources (
            resource_id, resource_type, payload_json, source_batch, ingested_at
        ) VALUES (?, ?, ?, ?, ?)
        """,
        rows,
    )
    connection.commit()
    return len(rows)


def _reference_id(reference: str, expected_prefix: str) -> str:
    prefix = expected_prefix + "/"
    if not reference.startswith(prefix):
        raise ValueError("unexpected reference: {0}".format(reference))
    return reference[len(prefix) :]


def _region_from_patient(patient: Dict[str, Any]) -> str:
    for extension in patient.get("extension", []):
        if extension.get("url") == "urn:synthetic:region":
            return str(extension["valueCode"])
    raise ValueError("synthetic region extension is missing")


def stage_resources(connection: sqlite3.Connection) -> None:
    """Create typed patient and procedure rows from raw JSON."""

    patient_rows = []
    patient_source = connection.execute(
        "SELECT payload_json FROM raw_resources WHERE resource_type = 'Patient' ORDER BY resource_id"
    ).fetchall()
    for row in patient_source:
        patient = json.loads(row["payload_json"])
        birth_year = int(str(patient["birthDate"])[:4])
        centre_id = _reference_id(
            str(patient["managingOrganization"]["reference"]), "Organization"
        )
        patient_rows.append(
            (
                str(patient["id"]),
                centre_id,
                _region_from_patient(patient),
                age_band_for_year(birth_year),
                str(patient["gender"]),
            )
        )

    connection.executemany(
        """
        INSERT INTO stg_patients (patient_id, centre_id, region, age_band, sex)
        VALUES (?, ?, ?, ?, ?)
        """,
        patient_rows,
    )

    procedure_rows = []
    procedure_source = connection.execute(
        "SELECT payload_json FROM raw_resources WHERE resource_type = 'Procedure' ORDER BY resource_id"
    ).fetchall()
    for row in procedure_source:
        procedure = json.loads(row["payload_json"])
        procedure_rows.append(
            (
                str(procedure["id"]),
                _reference_id(str(procedure["subject"]["reference"]), "Patient"),
                _reference_id(str(procedure["location"]["reference"]), "Location"),
                str(procedure["code"]["coding"][0]["code"]),
                str(procedure["performedDateTime"])[:10],
            )
        )

    connection.executemany(
        """
        INSERT INTO stg_procedures (
            procedure_id, patient_id, centre_id, procedure_code, event_date
        ) VALUES (?, ?, ?, ?, ?)
        """,
        procedure_rows,
    )
    connection.commit()
