"""Exercise Core's monthly input storage and mixed-period dispatch."""

import pytest

from policyengine_us import Simulation


ANSWERS = (
    "is_incarcerated",
    "ssi_medicaid_pays_for_care",
    "ssi_private_insurance_helps_pay_majority_of_care",
    "ssi_medicaid_pays_majority_of_care",
    "ssi_lives_in_medical_treatment_facility",
)


@pytest.mark.parametrize("entry", ["2026-01", "2026"])
@pytest.mark.parametrize("paired", [False, True])
def test_monthly_answers(entry, paired):
    people = {"first": {name: {entry: True} for name in ANSWERS}}
    if paired:
        people["second"] = {name: {"2026-02": True} for name in ANSWERS}
    situation = {"people": people}
    for group in ("households", "families", "tax_units", "marital_units", "spm_units"):
        situation[group] = {person: {"members": [person]} for person in people}

    simulation = Simulation(situation=situation)
    for month in range(1, 13):
        period = f"2026-{month:02d}"
        expected = [entry == "2026" or month == 1]
        if paired:
            expected.append(month == 2)
        for name in ANSWERS:
            assert simulation.calculate(name, period).tolist() == expected, (
                name,
                period,
            )
