"""The first discount month follows from the programs left on the FCC's lists.

Under current law the Emergency Broadband Benefit (EBB) and the Affordable
Connectivity Program (ACP) both list approval for school meals, and the EBB
lists Lifeline eligibility. Only a reform takes one of them off. Two of the
three cases build a reformed model.
"""

import numpy as np
import pytest

from policyengine_us import Simulation
from policyengine_us.system import system

MEALS = "is_approved_for_free_or_reduced_price_school_meals"
LISTS = {
    2021: "gov.fcc.ebb.categorical_eligibility",
    2022: "gov.fcc.acp.categorical_eligibility",
}


def both_years(value):
    return {2021: value, 2022: value}


# Each parent earns $69,000, above 200% of the poverty line for two, so income
# opens nothing. SNAP from November opens Lifeline and the child's school meals.
# A migratory child has the meals all year, and housing assistance opens
# Lifeline all year.
PARENT = {"age": both_years(36), "employment_income": both_years(69_000)}
CHILD = {"age": both_years(10), "is_in_k12_school": both_years(True)}
UNIT = {
    "broadband_cost": both_years(1_200),
    "receives_snap": {"2021-11": True, "2022-01": False, "2022-11": True},
}
MIGRATORY = ["migratory_parent", "migratory_child"]
HOUSING = ["housing_parent", "housing_child"]
SITUATION = {
    "people": {
        "migratory_parent": PARENT,
        "migratory_child": {**CHILD, "is_migratory_child": both_years(True)},
        "housing_parent": PARENT,
        "housing_child": CHILD,
    },
    "tax_units": {
        "migratory_tax": {"members": MIGRATORY},
        "housing_tax": {"members": HOUSING},
    },
    "spm_units": {
        "migratory": {"members": MIGRATORY, **UNIT},
        "housing": {
            "members": HOUSING,
            "receives_housing_assistance": both_years(True),
            **UNIT,
        },
    },
    "households": {
        "migratory_home": {"members": MIGRATORY, "state_code": both_years("OH")},
        "housing_home": {"members": HOUSING, "state_code": both_years("OH")},
    },
}


def without(program):
    """A reform that takes the program off both lists."""
    reform = {}
    for year, path in LISTS.items():
        listed = system.parameters.get_child(path)(f"{year}-01-01")
        kept = [name for name in listed if name != program]
        reform[path] = {f"{year}-01-01.{year}-12-31": kept}
    return reform


# The families stand in the order migratory, housing. Internet costs
# $1,200 / 12 = $100 a month. Lifeline takes off $9.25, and $90.75 is above both
# caps. The EBB paid $50 a month from May 2021: 8 x $50 = $400, or 2 x $50 = $100
# from November. The ACP paid $30 a month in all of 2022: 12 x $30 = $360, or
# 2 x $30 = $60 from November.
@pytest.mark.parametrize(
    ("program", "ebb_month", "ebb", "acp_month", "acp"),
    [
        # The meals cover the first family from January, Lifeline the second.
        pytest.param(None, [1, 1], [400, 400], [1, 1], [360, 360], id="current-law"),
        # The first family is left with Lifeline through SNAP, from November.
        pytest.param(
            MEALS, [11, 1], [100, 400], [11, 1], [60, 360], id="without-school-meals"
        ),
        # The second family is left with school meals through SNAP, from November.
        # The ACP's list names lifeline instead, so the ACP stays as it is.
        pytest.param(
            "is_lifeline_eligible",
            [1, 11],
            [400, 100],
            [1, 1],
            [360, 360],
            id="without-lifeline",
        ),
    ],
)
def test_first_month_follows_the_listed_programs(
    program, ebb_month, ebb, acp_month, acp
):
    simulation = Simulation(
        situation=SITUATION, reform=without(program) if program else None
    )
    for name, year, expected in (
        ("ebb_first_month", 2021, ebb_month),
        ("ebb", 2021, ebb),
        ("acp_first_month", 2022, acp_month),
        ("acp", 2022, acp),
    ):
        np.testing.assert_array_equal(
            simulation.calculate(name, year), expected, f"{name} in {year}"
        )
