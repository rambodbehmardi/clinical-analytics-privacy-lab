"""Blocking data-quality checks for the fast path."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date
from typing import List


@dataclass(frozen=True)
class QualityResult:
    check_name: str
    passed: bool
    observed_value: str
    details: str


class DataQualityError(RuntimeError):
    """Raised when one or more blocking checks fail."""


def _json_shape_failures(connection: sqlite3.Connection) -> int:
    failures = 0
    rows = connection.execute(
        "SELECT resource_id, resource_type, payload_json FROM raw_resources"
    ).fetchall()
    for row in rows:
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, json.JSONDecodeError):
            failures += 1
            continue
        if payload.get("id") != row["resource_id"]:
            failures += 1
        if payload.get("resourceType") != row["resource_type"]:
            failures += 1
        tags = payload.get("meta", {}).get("tag", [])
        if not any(tag.get("code") == "synthetic-only" for tag in tags):
            failures += 1
    return failures


def _invalid_event_dates(connection: sqlite3.Connection) -> int:
    failures = 0
    for row in connection.execute("SELECT event_date FROM stg_procedures"):
        try:
            date.fromisoformat(str(row["event_date"]))
        except ValueError:
            failures += 1
    return failures


def run_quality_checks(connection: sqlite3.Connection) -> List[QualityResult]:
    """Run and persist blocking checks."""

    invalid_types = connection.execute(
        """
        SELECT COUNT(*) AS value
        FROM raw_resources
        WHERE resource_type NOT IN ('Patient', 'Encounter', 'Procedure')
        """
    ).fetchone()["value"]
    orphan_procedures = connection.execute(
        """
        SELECT COUNT(*) AS value
        FROM stg_procedures AS p
        LEFT JOIN stg_patients AS d ON d.patient_id = p.patient_id
        WHERE d.patient_id IS NULL
        """
    ).fetchone()["value"]
    centre_mismatches = connection.execute(
        """
        SELECT COUNT(*) AS value
        FROM stg_procedures AS p
        JOIN stg_patients AS d ON d.patient_id = p.patient_id
        WHERE p.centre_id <> d.centre_id
        """
    ).fetchone()["value"]
    patient_raw = connection.execute(
        "SELECT COUNT(*) AS value FROM raw_resources WHERE resource_type = 'Patient'"
    ).fetchone()["value"]
    patient_staged = connection.execute(
        "SELECT COUNT(*) AS value FROM stg_patients"
    ).fetchone()["value"]
    procedure_raw = connection.execute(
        "SELECT COUNT(*) AS value FROM raw_resources WHERE resource_type = 'Procedure'"
    ).fetchone()["value"]
    procedure_staged = connection.execute(
        "SELECT COUNT(*) AS value FROM stg_procedures"
    ).fetchone()["value"]
    json_shape_failures = _json_shape_failures(connection)
    invalid_event_dates = _invalid_event_dates(connection)

    results = [
        QualityResult(
            "allowed_resource_types",
            invalid_types == 0,
            str(invalid_types),
            "number of raw rows with an unexpected resource type",
        ),
        QualityResult(
            "raw_json_identity_and_marker",
            json_shape_failures == 0,
            str(json_shape_failures),
            "number of raw JSON identity or synthetic-marker failures",
        ),
        QualityResult(
            "patient_stage_reconciliation",
            patient_raw == patient_staged,
            "{0}/{1}".format(patient_staged, patient_raw),
            "staged patient rows divided by raw patient rows",
        ),
        QualityResult(
            "procedure_stage_reconciliation",
            procedure_raw == procedure_staged,
            "{0}/{1}".format(procedure_staged, procedure_raw),
            "staged procedure rows divided by raw procedure rows",
        ),
        QualityResult(
            "procedure_referential_integrity",
            orphan_procedures == 0,
            str(orphan_procedures),
            "number of staged procedures without a staged patient",
        ),
        QualityResult(
            "procedure_centre_consistency",
            centre_mismatches == 0,
            str(centre_mismatches),
            "number of procedure and patient centre mismatches",
        ),
        QualityResult(
            "valid_procedure_dates",
            invalid_event_dates == 0,
            str(invalid_event_dates),
            "number of procedure dates that are not ISO calendar dates",
        ),
    ]

    connection.execute("DELETE FROM quality_results")
    connection.executemany(
        """
        INSERT INTO quality_results (
            check_name, passed, observed_value, details
        ) VALUES (?, ?, ?, ?)
        """,
        [
            (
                result.check_name,
                int(result.passed),
                result.observed_value,
                result.details,
            )
            for result in results
        ],
    )
    connection.commit()
    return results


def require_quality(results: List[QualityResult]) -> None:
    failures = [result.check_name for result in results if not result.passed]
    if failures:
        raise DataQualityError("blocking data-quality checks failed: {0}".format(", ".join(failures)))
