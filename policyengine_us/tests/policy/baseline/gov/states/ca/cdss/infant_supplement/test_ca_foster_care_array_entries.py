import numpy as np
import pytest
from policyengine_us import Simulation


def test_an_array_set_after_the_situation_keeps_its_answers():
    parent = {
        "age": {"2025": 19},
        "is_in_foster_care": {"2025": True},
        "own_children_in_household": {"2025": 1},
    }
    simulation = Simulation(
        situation={
            "people": {"first": parent, "second": dict(parent)},
            "households": {
                "one": {"members": ["first"], "state_code": {"2025": "CA"}},
                "two": {"members": ["second"], "state_code": {"2025": "CA"}},
            },
        }
    )
    simulation.set_input(
        "ca_foster_care_minor_dependent", "2025-01", np.array([True, False])
    )
    eligible = simulation.calculate(
        "ca_la_infant_supplement_eligible_person", "2025-01"
    )
    assert eligible.tolist() == [True, False]


@pytest.mark.parametrize("entered", ["first", "second"])
@pytest.mark.parametrize("write", ["january", "year", "monthly", "pregnancy"])
def test_an_array_set_after_one_entry_answers_for_everybody(entered, write):
    name = "ca_foster_care_minor_dependent"
    period = "2025-01" if write == "january" else "2025"
    parent = {"age": {"2025": 17}}
    if write == "pregnancy":
        parent["current_pregnancy_month"] = {
            "2025-01": 7,
            "2025-02": 8,
            "2025-03": 9,
            "2025-04": 0,
        }
    else:
        parent["own_children_in_household"] = {"2025": 1}
    people = {"first": dict(parent), "second": dict(parent)}
    people[entered][name] = {period: True}
    simulation = Simulation(
        situation={
            "people": people,
            "households": {
                "one": {"members": ["first"], "state_code": {"2025": "CA"}},
                "two": {"members": ["second"], "state_code": {"2025": "CA"}},
            },
        }
    )
    if write in ("monthly", "pregnancy"):
        for month in range(1, 13):
            simulation.set_input(name, f"2025-{month:02}", np.array([True, True]))
    else:
        simulation.set_input(name, period, np.array([True, True]))

    if write == "pregnancy":
        # CDSS ACL 21-123 pays $900 in pregnancy months 7–9, or 3 × $900.
        payment = simulation.calculate("ca_la_expectant_parent_payment", "2025")
        assert payment.tolist() == [2_700.0000, 2_700.0000]
    else:
        # CDSS ACL 16-57 pays $900 per child per month, or 12 × $900 for 2025.
        january = simulation.calculate("ca_la_infant_supplement", "2025-01")
        assert january.tolist() == [900.0000, 900.0000]
        if period == "2025":
            payment = simulation.calculate("ca_la_infant_supplement", period)
            assert payment.tolist() == [10_800.0000, 10_800.0000]
