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
