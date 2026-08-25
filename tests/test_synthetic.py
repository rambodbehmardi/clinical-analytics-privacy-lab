from clinical_privacy_lab.synthetic import age_band_for_year, generate_resources


def test_generator_is_deterministic_and_visibly_synthetic():
    first = generate_resources(patient_count=12, seed=99)
    second = generate_resources(patient_count=12, seed=99)

    assert first == second
    assert {resource["resourceType"] for resource in first} == {
        "Patient",
        "Encounter",
        "Procedure",
    }
    assert all(resource["id"].startswith("syn-") for resource in first)
    assert all(
        resource["meta"]["tag"][0]["code"] == "synthetic-only"
        for resource in first
    )


def test_age_bands_use_the_fixed_reference_year():
    assert age_band_for_year(2012) == "0-17"
    assert age_band_for_year(1990) == "18-39"
    assert age_band_for_year(1970) == "40-64"
    assert age_band_for_year(1950) == "65+"
