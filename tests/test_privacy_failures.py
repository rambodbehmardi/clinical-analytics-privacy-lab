from clinical_privacy_lab.database import connect_database, create_schema
from clinical_privacy_lab.privacy import privacy_failures


def test_privacy_audit_detects_a_released_cell_below_k(tmp_path):
    connection = connect_database(tmp_path / "broken.sqlite")
    try:
        create_schema(connection)
        connection.execute(
            """
            INSERT INTO mart_procedure_counts (
                cell_key, centre_id, region, age_band, procedure_code,
                released_patient_count, released_procedure_count,
                suppressed, k_threshold
            ) VALUES ('cell', 'syn-centre-a', 'syn-north', '40-64',
                      'SYN-PROC-B', 2, 2, 0, 5)
            """
        )
        connection.execute(
            """
            INSERT INTO privacy_audit (
                cell_key, rule_name, k_threshold, decision, evaluated_at
            ) VALUES ('cell', 'distinct-patient-k-anonymity', 5,
                      'release', '2026-01-01T00:00:00Z')
            """
        )
        connection.commit()

        assert "released cells below k" in privacy_failures(connection)
    finally:
        connection.close()
