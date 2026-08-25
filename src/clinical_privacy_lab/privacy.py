"""Privacy-safe aggregate construction and validation."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Dict, List

from clinical_privacy_lab.synthetic import SYNTHETIC_EPOCH


class PrivacyAuditError(RuntimeError):
    """Raised when the public mart breaks a privacy invariant."""


def _cell_key(centre_id: str, region: str, age_band: str, procedure_code: str) -> str:
    grain = "|".join((centre_id, region, age_band, procedure_code))
    return hashlib.sha256(grain.encode("utf-8")).hexdigest()[:20]


def build_privacy_mart(connection: sqlite3.Connection, k_threshold: int) -> None:
    if k_threshold < 2:
        raise ValueError("k_threshold must be at least 2")

    connection.execute("DELETE FROM mart_procedure_counts")
    connection.execute("DELETE FROM privacy_audit")
    groups = connection.execute(
        """
        SELECT
            d.centre_id,
            d.region,
            d.age_band,
            p.procedure_code,
            COUNT(DISTINCT p.patient_id) AS patient_count,
            COUNT(*) AS procedure_count
        FROM stg_procedures AS p
        JOIN stg_patients AS d ON d.patient_id = p.patient_id
        GROUP BY d.centre_id, d.region, d.age_band, p.procedure_code
        ORDER BY d.centre_id, d.region, d.age_band, p.procedure_code
        """
    ).fetchall()

    mart_rows = []
    audit_rows = []
    for group in groups:
        patient_count = int(group["patient_count"])
        procedure_count = int(group["procedure_count"])
        suppressed = patient_count < k_threshold
        cell_key = _cell_key(
            str(group["centre_id"]),
            str(group["region"]),
            str(group["age_band"]),
            str(group["procedure_code"]),
        )
        mart_rows.append(
            (
                cell_key,
                group["centre_id"],
                group["region"],
                group["age_band"],
                group["procedure_code"],
                None if suppressed else patient_count,
                None if suppressed else procedure_count,
                int(suppressed),
                k_threshold,
            )
        )
        audit_rows.append(
            (
                cell_key,
                "distinct-patient-k-anonymity",
                k_threshold,
                "suppress" if suppressed else "release",
                SYNTHETIC_EPOCH,
            )
        )

    connection.executemany(
        """
        INSERT INTO mart_procedure_counts (
            cell_key, centre_id, region, age_band, procedure_code,
            released_patient_count, released_procedure_count,
            suppressed, k_threshold
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        mart_rows,
    )
    connection.executemany(
        """
        INSERT INTO privacy_audit (
            cell_key, rule_name, k_threshold, decision, evaluated_at
        ) VALUES (?, ?, ?, ?, ?)
        """,
        audit_rows,
    )
    connection.commit()


def privacy_failures(connection: sqlite3.Connection) -> List[str]:
    failures: List[str] = []
    low_released = connection.execute(
        """
        SELECT COUNT(*) AS value
        FROM mart_procedure_counts
        WHERE suppressed = 0 AND released_patient_count < k_threshold
        """
    ).fetchone()["value"]
    if low_released:
        failures.append("released cells below k")

    visible_suppressed = connection.execute(
        """
        SELECT COUNT(*) AS value
        FROM mart_procedure_counts
        WHERE suppressed = 1
          AND (released_patient_count IS NOT NULL OR released_procedure_count IS NOT NULL)
        """
    ).fetchone()["value"]
    if visible_suppressed:
        failures.append("suppressed cells expose counts")

    missing_audit = connection.execute(
        """
        SELECT COUNT(*) AS value
        FROM mart_procedure_counts AS m
        LEFT JOIN privacy_audit AS a ON a.cell_key = m.cell_key
        WHERE a.cell_key IS NULL
        """
    ).fetchone()["value"]
    if missing_audit:
        failures.append("mart cells without an audit decision")

    audit_with_hidden_count = {
        str(row["name"])
        for row in connection.execute("PRAGMA table_info(privacy_audit)")
    }.intersection({"patient_count", "procedure_count", "observed_count"})
    if audit_with_hidden_count:
        failures.append("privacy audit schema stores hidden counts")
    return failures


def require_privacy(connection: sqlite3.Connection) -> None:
    failures = privacy_failures(connection)
    if failures:
        raise PrivacyAuditError("privacy checks failed: {0}".format(", ".join(failures)))


def export_public_mart(connection: sqlite3.Connection, output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = connection.execute(
        """
        SELECT
            centre_id,
            region,
            age_band,
            procedure_code,
            released_patient_count,
            released_procedure_count,
            suppressed,
            k_threshold
        FROM mart_procedure_counts
        ORDER BY centre_id, region, age_band, procedure_code
        """
    ).fetchall()
    headers = [
        "centre_id",
        "region",
        "age_band",
        "procedure_code",
        "released_patient_count",
        "released_procedure_count",
        "suppressed",
        "k_threshold",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for row in rows:
            writer.writerow([row[header] for header in headers])
    return len(rows)


def export_privacy_summary(
    connection: sqlite3.Connection,
    output_path: Path,
    k_threshold: int,
) -> Dict[str, int]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    released = int(
        connection.execute(
            "SELECT COUNT(*) AS value FROM mart_procedure_counts WHERE suppressed = 0"
        ).fetchone()["value"]
    )
    suppressed = int(
        connection.execute(
            "SELECT COUNT(*) AS value FROM mart_procedure_counts WHERE suppressed = 1"
        ).fetchone()["value"]
    )
    summary = {
        "contract_version": 1,
        "k_threshold": k_threshold,
        "released_cells": released,
        "suppressed_cells": suppressed,
        "total_cells": released + suppressed,
    }
    payload = {
        **summary,
        "synthetic_only": True,
        "evaluated_at": SYNTHETIC_EPOCH,
        "hidden_cell_counts_recorded": False,
    }
    output_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary
