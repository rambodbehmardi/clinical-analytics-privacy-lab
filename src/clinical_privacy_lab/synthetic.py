"""Deterministic generation of visibly synthetic FHIR-like resources."""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any, Dict, List


SYNTHETIC_EPOCH = "2026-01-01T00:00:00Z"
CENTRES = ("syn-centre-a", "syn-centre-b", "syn-centre-c")
REGIONS_BY_CENTRE = {
    "syn-centre-a": ("syn-north", "syn-central"),
    "syn-centre-b": ("syn-east", "syn-central"),
    "syn-centre-c": ("syn-west", "syn-central"),
}
PROCEDURE_CODES = ("SYN-PROC-COMMON", "SYN-PROC-B", "SYN-PROC-C", "SYN-PROC-RARE")


def age_band_for_year(birth_year: int, reference_year: int = 2026) -> str:
    """Return a broad, deterministic age band."""

    age = reference_year - birth_year
    if age < 18:
        return "0-17"
    if age < 40:
        return "18-39"
    if age < 65:
        return "40-64"
    return "65+"


def _weighted_birth_year(rng: random.Random) -> int:
    band = rng.choices(
        population=("0-17", "18-39", "40-64", "65+"),
        weights=(10, 30, 40, 20),
        k=1,
    )[0]
    ranges = {
        "0-17": (2009, 2020),
        "18-39": (1987, 2008),
        "40-64": (1962, 1986),
        "65+": (1938, 1961),
    }
    lower, upper = ranges[band]
    return rng.randint(lower, upper)


def _synthetic_birth_date(rng: random.Random, birth_year: int) -> str:
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    return date(birth_year, month, day).isoformat()


def generate_resources(patient_count: int = 240, seed: int = 2026) -> List[Dict[str, Any]]:
    """Generate deterministic Patient, Encounter, and Procedure dictionaries.

    The output is intentionally FHIR-like rather than conformant FHIR.
    """

    if patient_count < 1:
        raise ValueError("patient_count must be at least 1")

    rng = random.Random(seed)
    resources: List[Dict[str, Any]] = []
    event_start = date(2025, 1, 1)

    for index in range(1, patient_count + 1):
        patient_id = "syn-patient-{0:05d}".format(index)
        encounter_id = "syn-encounter-{0:05d}".format(index)
        centre_id = CENTRES[(index - 1) % len(CENTRES)]
        region_options = REGIONS_BY_CENTRE[centre_id]
        region = region_options[(index + seed) % len(region_options)]
        birth_year = _weighted_birth_year(rng)
        birth_date = _synthetic_birth_date(rng, birth_year)
        sex = rng.choice(("female", "male", "unknown"))
        encounter_date = event_start + timedelta(days=rng.randint(0, 364))

        resources.append(
            {
                "resourceType": "Patient",
                "id": patient_id,
                "meta": {"tag": [{"code": "synthetic-only"}]},
                "gender": sex,
                "birthDate": birth_date,
                "managingOrganization": {"reference": "Organization/{0}".format(centre_id)},
                "extension": [
                    {
                        "url": "urn:synthetic:region",
                        "valueCode": region,
                    }
                ],
            }
        )
        resources.append(
            {
                "resourceType": "Encounter",
                "id": encounter_id,
                "meta": {"tag": [{"code": "synthetic-only"}]},
                "status": "finished",
                "subject": {"reference": "Patient/{0}".format(patient_id)},
                "serviceProvider": {"reference": "Organization/{0}".format(centre_id)},
                "period": {
                    "start": "{0}T09:00:00Z".format(encounter_date.isoformat()),
                    "end": "{0}T11:00:00Z".format(encounter_date.isoformat()),
                },
            }
        )

        procedure_total = 1 + rng.randrange(3)
        for sequence in range(1, procedure_total + 1):
            procedure_id = "syn-procedure-{0:05d}-{1}".format(index, sequence)
            procedure_code = rng.choices(
                population=PROCEDURE_CODES,
                weights=(65, 20, 10, 5),
                k=1,
            )[0]
            event_date = encounter_date + timedelta(days=sequence - 1)
            resources.append(
                {
                    "resourceType": "Procedure",
                    "id": procedure_id,
                    "meta": {"tag": [{"code": "synthetic-only"}]},
                    "status": "completed",
                    "subject": {"reference": "Patient/{0}".format(patient_id)},
                    "encounter": {"reference": "Encounter/{0}".format(encounter_id)},
                    "performedDateTime": "{0}T10:00:00Z".format(event_date.isoformat()),
                    "code": {
                        "coding": [
                            {
                                "system": "urn:synthetic:procedure-code",
                                "code": procedure_code,
                            }
                        ]
                    },
                    "location": {"reference": "Location/{0}".format(centre_id)},
                }
            )

    return resources
