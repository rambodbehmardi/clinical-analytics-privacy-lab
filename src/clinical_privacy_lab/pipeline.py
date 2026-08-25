"""End-to-end fast-path orchestration."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict

from clinical_privacy_lab.database import (
    connect_database,
    create_schema,
    load_raw_resources,
    stage_resources,
)
from clinical_privacy_lab.privacy import (
    build_privacy_mart,
    export_privacy_summary,
    export_public_mart,
    require_privacy,
)
from clinical_privacy_lab.quality import require_quality, run_quality_checks
from clinical_privacy_lab.synthetic import generate_resources


@dataclass(frozen=True)
class PipelineSummary:
    resource_count: int
    patient_count: int
    procedure_count: int
    quality_check_count: int
    released_cells: int
    suppressed_cells: int
    total_cells: int
    k_threshold: int
    seed: int

    def to_dict(self) -> Dict[str, int]:
        return asdict(self)


def run_pipeline(
    database_path: Path,
    public_output_path: Path,
    audit_output_path: Path,
    patient_count: int = 240,
    seed: int = 2026,
    k_threshold: int = 5,
) -> PipelineSummary:
    """Run generation, staging, quality, privacy, and export."""

    database_path = Path(database_path)
    public_output_path = Path(public_output_path)
    audit_output_path = Path(audit_output_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    if database_path.exists():
        database_path.unlink()

    resources = generate_resources(patient_count=patient_count, seed=seed)
    source_batch = "synthetic-{0}-{1}".format(seed, patient_count)
    connection = connect_database(database_path)
    try:
        create_schema(connection)
        resource_count = load_raw_resources(connection, resources, source_batch)
        stage_resources(connection)
        quality_results = run_quality_checks(connection)
        require_quality(quality_results)
        build_privacy_mart(connection, k_threshold=k_threshold)
        require_privacy(connection)
        total_cells = export_public_mart(connection, public_output_path)
        privacy_summary = export_privacy_summary(
            connection,
            audit_output_path,
            k_threshold=k_threshold,
        )
        staged_procedures = int(
            connection.execute("SELECT COUNT(*) AS value FROM stg_procedures").fetchone()["value"]
        )
    finally:
        connection.close()

    return PipelineSummary(
        resource_count=resource_count,
        patient_count=patient_count,
        procedure_count=staged_procedures,
        quality_check_count=len(quality_results),
        released_cells=privacy_summary["released_cells"],
        suppressed_cells=privacy_summary["suppressed_cells"],
        total_cells=total_cells,
        k_threshold=k_threshold,
        seed=seed,
    )
