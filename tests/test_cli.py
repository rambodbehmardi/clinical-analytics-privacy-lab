import json

from clinical_privacy_lab.cli import main


def test_cli_runs_the_fast_path(tmp_path, capsys):
    exit_code = main(
        [
            "run",
            "--db",
            str(tmp_path / "lab.sqlite"),
            "--output",
            str(tmp_path / "public.csv"),
            "--audit",
            str(tmp_path / "audit.json"),
            "--patients",
            "90",
            "--seed",
            "18",
            "--k",
            "4",
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["patient_count"] == 90
    assert payload["k_threshold"] == 4
    assert (tmp_path / "public.csv").is_file()
