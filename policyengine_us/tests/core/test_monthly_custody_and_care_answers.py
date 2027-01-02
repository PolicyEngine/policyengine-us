"""Exercise Core's monthly input storage and mixed-period dispatch."""

import pytest

from policyengine_us import Simulation


@pytest.mark.parametrize("entry", ["2026-01", "2026"])
@pytest.mark.parametrize("paired", [False, True])
def test_monthly_answers(entry, paired):
    people = {"first": {"is_incarcerated": {entry: True}}}
    if paired:
        people["second"] = {"is_incarcerated": {"2026-02": True}}
    situation = {"people": people}
    for group in ("households", "families", "tax_units", "marital_units", "spm_units"):
        situation[group] = {person: {"members": [person]} for person in people}

    simulation = Simulation(situation=situation)
    for month in range(1, 13):
        period = f"2026-{month:02d}"
        expected = [entry == "2026" or month == 1]
        if paired:
            expected.append(month == 2)
        actual = simulation.calculate("is_incarcerated", period)
        assert actual.tolist() == expected, period


@pytest.mark.parametrize(
    "entry,value", [("2026-01", True), ("2026", True), ("2026", False)]
)
@pytest.mark.parametrize("paired", [False, True])
def test_monthly_ssi_care_answers(entry, value, paired):
    answers = (
        "ssi_private_insurance_helps_pay_majority_of_care",
        "ssi_temporary_institutionalization_applies",
    )
    people = {"first": {name: {entry: value} for name in answers}}
    if paired:
        people["second"] = {name: {"2026-02": True} for name in answers}
    situation = {"people": people}
    for group in ("households", "families", "tax_units", "marital_units", "spm_units"):
        situation[group] = {person: {"members": [person]} for person in people}

    simulation = Simulation(situation=situation)
    for month in range(1, 13):
        period = f"2026-{month:02d}"
        expected = [value and (entry == "2026" or month == 1)]
        if paired:
            expected.append(month == 2)
        for name in answers:
            assert simulation.calculate(name, period).tolist() == expected, (
                name,
                period,
            )
