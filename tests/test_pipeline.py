import csv
import json
import sqlite3

from clinical_privacy_lab.pipeline import run_pipeline


def test_end_to_end_pipeline_builds_quality_gated_public_outputs(tmp_path):
    database_path = tmp_path / "lab.sqlite"
    public_path = tmp_path / "public.csv"
    audit_path = tmp_path / "audit.json"

    summary = run_pipeline(
        database_path=database_path,
        public_output_path=public_path,
        audit_output_path=audit_path,
        patient_count=240,
        seed=2026,
        k_threshold=5,
    )

    assert summary.patient_count == 240
    assert summary.resource_count > summary.patient_count * 2
    assert summary.procedure_count > summary.patient_count
    assert summary.quality_check_count == 7
    assert summary.released_cells > 0
    assert summary.suppressed_cells > 0
    assert summary.total_cells == summary.released_cells + summary.suppressed_cells

    with public_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) == summary.total_cells
    assert set(rows[0]) == {
        "centre_id",
        "region",
        "age_band",
        "procedure_code",
        "released_patient_count",
        "released_procedure_count",
        "suppressed",
        "k_threshold",
    }
    assert "patient_id" not in rows[0]
    assert "event_date" not in rows[0]

    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit["synthetic_only"] is True
    assert audit["hidden_cell_counts_recorded"] is False
    assert audit["k_threshold"] == 5


def test_suppressed_cells_hide_counts_and_released_cells_meet_k(tmp_path):
    database_path = tmp_path / "lab.sqlite"
    run_pipeline(
        database_path=database_path,
        public_output_path=tmp_path / "public.csv",
        audit_output_path=tmp_path / "audit.json",
        patient_count=240,
        seed=7,
        k_threshold=5,
    )

    connection = sqlite3.connect(str(database_path))
    connection.row_factory = sqlite3.Row
    try:
        suppressed = connection.execute(
            "SELECT * FROM mart_procedure_counts WHERE suppressed = 1"
        ).fetchall()
        released = connection.execute(
            "SELECT * FROM mart_procedure_counts WHERE suppressed = 0"
        ).fetchall()
        audit_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(privacy_audit)")
        }
        quality_failures = connection.execute(
            "SELECT COUNT(*) AS value FROM quality_results WHERE passed = 0"
        ).fetchone()["value"]
    finally:
        connection.close()

    assert suppressed
    assert released
    assert all(row["released_patient_count"] is None for row in suppressed)
    assert all(row["released_procedure_count"] is None for row in suppressed)
    assert all(row["released_patient_count"] >= row["k_threshold"] for row in released)
    assert not {"patient_count", "procedure_count", "observed_count"}.intersection(audit_columns)
    assert quality_failures == 0


def test_same_seed_produces_the_same_public_csv(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    run_pipeline(
        database_path=first / "lab.sqlite",
        public_output_path=first / "public.csv",
        audit_output_path=first / "audit.json",
        patient_count=120,
        seed=44,
        k_threshold=4,
    )
    run_pipeline(
        database_path=second / "lab.sqlite",
        public_output_path=second / "public.csv",
        audit_output_path=second / "audit.json",
        patient_count=120,
        seed=44,
        k_threshold=4,
    )

    assert (first / "public.csv").read_bytes() == (second / "public.csv").read_bytes()
    assert (first / "audit.json").read_bytes() == (second / "audit.json").read_bytes()
