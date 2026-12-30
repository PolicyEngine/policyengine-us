"""Check population independence through Core's masks and entity projectors.

YAML covers payment amounts. Hypothesis varies states, household membership,
tax units, income, bills and child care ratings, then compares each household
with its results in isolation. Fresh simulations share the default US system;
they keep their own inputs and calculation caches. This file runs in the
existing rest-python core group.
"""

import numpy as np
from hypothesis import example, given, settings, strategies as st

from policyengine_us import Simulation
from policyengine_us.variables.household.demographic.geographic.state_code import (
    StateCode,
)

YEAR = 2026
STATES = tuple(
    state.name
    for state in StateCode
    if state.name not in {"GU", "MP", "PW", "PR", "VI", "AA", "AE", "AP"}
)
OUTPUTS = (
    "dc_liheap_payment",
    "il_liheap_base_payment",
    "il_liheap",
    "il_ihwap_categorically_eligible",
    "il_ihwap_eligible",
    "la_refundable_school_readiness_credit",
    "la_non_refundable_school_readiness_credit_potential",
    "la_non_refundable_school_readiness_credit",
)


@st.composite
def households(draw):
    return (
        draw(st.sampled_from(STATES)),
        draw(
            st.lists(
                st.tuples(
                    st.integers(0, 2),  # children per tax unit
                    st.integers(0, 100_000),  # adult earnings
                    st.integers(0, 5_000),  # heating bill
                    st.integers(0, 500),  # child care credit
                    st.integers(1, 5),  # facility rating
                ),
                min_size=1,
                max_size=2,
            )
        ),
    )


def _calculate(households):
    situation = {
        group: {}
        for group in (
            "people",
            "marital_units",
            "tax_units",
            "families",
            "spm_units",
            "households",
        )
    }
    for i, (state, tax_units) in enumerate(households):
        household_members = []
        for j, (children, earnings, bill, credit, rating) in enumerate(tax_units):
            adult = f"adult_{i}_{j}"
            members = [adult] + [f"child_{i}_{j}_{k}" for k in range(children)]
            household_members.extend(members)
            for member in members:
                situation["people"][member] = {
                    "age": {YEAR: 40 if member == adult else 3},
                    "employment_income": {YEAR: earnings if member == adult else 0},
                    "heating_expense_person": {YEAR: bill if member == adult else 0},
                    "la_quality_rating_of_child_care_facility": {YEAR: rating},
                }
                situation["marital_units"][member] = {"members": [member]}
            situation["tax_units"][f"tax_unit_{i}_{j}"] = {
                "members": members,
                "la_refundable_cdcc": {YEAR: credit},
                "la_non_refundable_cdcc_potential": {YEAR: credit},
                "la_income_tax_before_non_refundable_credits": {YEAR: earnings * 0.03},
            }
        for group in ("families", "spm_units", "households"):
            situation[group][f"{group}_{i}"] = {"members": household_members}
        situation["households"][f"households_{i}"]["state_code"] = {YEAR: state}
    simulation = Simulation(situation=situation)
    return {name: simulation.calculate(name, YEAR).copy() for name in OUTPUTS}


@settings(max_examples=8, deadline=None, derandomize=True, database=None)
@example(
    population=[(state, [(1, 0, 2_000, 50, 5)]) for state in ("DC", "IL", "LA", "NY")]
)
@example(
    population=[
        ("DC", [(0, 0, 2_000, 0, 1)]),
        ("IL", [(0, 0, 2_000, 0, 1)]),
        ("LA", [(1, 0, 0, 50, 5), (0, 40_000, 0, 120, 4)]),
        ("LA", [(2, 30_000, 0, 75, 3)]),
        ("NY", [(0, 0, 0, 0, 1)]),
    ]
)
@given(population=st.lists(households(), min_size=1, max_size=5))
def test_households_keep_their_results_in_any_state_mix(population):
    combined = _calculate(population)
    isolated = [_calculate([household]) for household in population]
    for name in OUTPUTS:
        expected = np.concatenate([result[name] for result in isolated])
        np.testing.assert_array_equal(combined[name], expected, err_msg=name)


def test_oh_heap_replacing_identical_disability_answers():
    # A missing answer and an explicit no both appear as False in Core.
    flag = "is_permanently_and_totally_disabled"
    for counties in (("ASHTABULA", "FRANKLIN"), ("FRANKLIN", "ASHTABULA")):
        situation = {
            group: {}
            for group in (
                "people",
                "marital_units",
                "tax_units",
                "families",
                "spm_units",
                "households",
            )
        }
        for county in counties:
            person = {
                "age": {YEAR: 35},
                "employment_income": {YEAR: 4_200},
                "is_disabled": {YEAR: True},
                "ssi": {YEAR: 0},
            }
            if county == "FRANKLIN":
                person[flag] = {YEAR: False}
            situation["people"][county] = person
            for group in ("marital_units", "tax_units", "families"):
                situation[group][county] = {"members": [county]}
            situation["spm_units"][county] = {
                "members": [county],
                "heating_type": {YEAR: "PROPANE"},
                "heating_expense": {YEAR: 1_200},
                "oh_pipp_plus_enrolled": {YEAR: False},
            }
            situation["households"][county] = {
                "members": [county],
                "state_code": {YEAR: "OH"},
                "county": {YEAR: f"{county}_COUNTY_OH"},
            }

        # 304 - 50 x 0.19 = 294.50 -> 295 in Franklin. Ashtabula gets
        # 294.50 x 1.06 = 312.17, or 546.2975 with the 1.75 multiplier.
        for replace, blank, northern in (
            (False, False, 546),
            (True, False, 312),
            (True, True, 546),
        ):
            simulation = Simulation(situation=situation)
            if replace:
                simulation.set_input(flag, YEAR, [False, False])
            if blank:
                simulation.set_input(
                    "oh_liheap_disability_defaulted",
                    YEAR,
                    [county == "ASHTABULA" for county in counties],
                )
            expected = [
                northern if county == "ASHTABULA" else 295 for county in counties
            ]
            np.testing.assert_array_equal(
                simulation.calculate("oh_liheap", YEAR), expected
            )
