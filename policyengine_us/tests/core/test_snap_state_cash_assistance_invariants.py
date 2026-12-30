"""Check how SNAP budgets state and local cash grants supplied as inputs."""

import math

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

YEAR = 2026
MONTH = f"{YEAR}-01"
ADULT = {
    "age": {YEAR: 45},
    "meets_snap_general_work_requirements": {MONTH: True},
    "meets_snap_work_requirements_person": {MONTH: True},
}


def _add_unit(situation, state, people, **unit_inputs):
    unit = f"unit_{len(situation['spm_units'])}"
    members = [f"{unit}_person_{i}" for i in range(len(people))]
    situation["people"].update(zip(members, people, strict=True))
    situation["spm_units"][unit] = {"members": members, **unit_inputs}
    situation["households"][unit] = {
        "members": members,
        "state_code": {YEAR: state},
    }


@settings(max_examples=6, deadline=None, derandomize=True)
@given(amount=st.integers(250, 450), increase=st.integers(10, 100))
def test_snap_counts_each_unit_grant_once_and_lowers_the_allotment(amount, increase):
    situation = {"people": {}, "spm_units": {}, "households": {}}
    expected = []
    for state, grant in (
        ("NY", "ny_safety_net_assistance"),
        ("CA", "ca_ala_general_assistance"),
    ):
        for size in range(1, 5):
            # Hold eligibility and deductions fixed within each pair.
            for payment in (amount, amount + increase):
                _add_unit(
                    situation,
                    state,
                    [ADULT] * size,
                    is_snap_eligible={MONTH: True},
                    snap_deductions={MONTH: 200},
                    **{grant: {MONTH: payment}},
                )
                expected.append(payment)

    sim = Simulation(situation=situation)
    np.testing.assert_allclose(sim.calculate("snap_unearned_income", MONTH), expected)
    allotments = np.asarray(sim.calculate("snap_normal_allotment", MONTH))
    assert (allotments[1::2] < allotments[::2]).all()


@settings(max_examples=6, deadline=None, derandomize=True)
@given(amount=st.integers(1, 1_300), size=st.integers(2, 5))
def test_snap_applies_member_income_share_to_person_grants(amount, size):
    situation = {"people": {}, "spm_units": {}, "households": {}}
    expected = []
    for state, grant, capi_eligible in (
        ("IL", "il_aabd_person", False),
        ("CA", "ca_capi_person", True),
        ("CA", "ca_capi_person", False),
    ):
        for prorated in (False, True):
            recipient = {
                **ADULT,
                grant: {MONTH: amount},
                "is_snap_prorated_income_member": {MONTH: prorated},
                "is_snap_excluded_member": {MONTH: prorated},
            }
            _add_unit(
                situation,
                state,
                [recipient, *([ADULT] * (size - 1))],
                ca_capi_eligible={YEAR: capi_eligible},
            )
            paid = amount if state == "IL" or capi_eligible else 0
            counted = paid * (size - 1) / size if prorated else paid
            # Illinois drops the cents of each amount; California keeps them.
            expected.append(math.floor(counted) if state == "IL" else counted)

    sim = Simulation(situation=situation)
    np.testing.assert_allclose(
        sim.calculate("snap_unearned_income", MONTH), expected, atol=0.01
    )


def test_alameda_residence_uses_each_households_own_county_evidence():
    situation = {"people": {}, "spm_units": {}, "households": {}}
    for geography in (
        {"county_fips": "06001"},
        {},
        {"county_fips": "99999"},
        {"county_str": "ALAMEDA_COUNTY_CA"},
        {"county_str": "LOS_ANGELES_COUNTY_CA"},
        {"county": "ALAMEDA_COUNTY_CA"},
    ):
        _add_unit(situation, "CA", [ADULT])
        household = next(reversed(situation["households"].values()))
        household.update({key: {YEAR: value} for key, value in geography.items()})

    sim = Simulation(situation=situation)
    # An earlier county read can populate the first-county fallback cache.
    sim.calculate("county_str", YEAR)
    np.testing.assert_array_equal(
        sim.calculate("in_ala", YEAR), [True, False, False, True, False, True]
    )


def test_illinois_aabd_electricity_allowance_with_california_care_household():
    situation = {"people": {}, "spm_units": {}, "households": {}}
    _add_unit(
        situation,
        "IL",
        [{"age": {YEAR: 70}, "pre_subsidy_rent": {YEAR: 7_200}}],
        takes_up_housing_assistance_if_eligible={YEAR: False},
        pre_subsidy_electricity_expense={YEAR: 1_200},
    )
    situation["households"]["unit_0"]["county_str"] = {YEAR: "COOK_COUNTY_IL"}
    _add_unit(
        situation,
        "CA",
        [ADULT, {"age": {YEAR: 3}, "is_tax_unit_dependent": {YEAR: True}}],
        pre_subsidy_electricity_expense={YEAR: 1_200},
    )

    sim = Simulation(situation=situation)
    # Calculate SNAP first to exercise the mixed-state dependency path.
    sim.calculate("snap", MONTH)
    # The single Cook County renter gets the $5.55 electricity allowance.
    np.testing.assert_allclose(
        sim.calculate("il_aabd_utility_allowance", MONTH), [5.55, 0], atol=0.01
    )


def test_snap_counts_a_twelfth_of_calculated_ohio_cash_in_each_month():
    # Inspect the TANF component before SNAP applies its own cents rule.
    from policyengine_core.periods import period
    from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income import (
        unit_income,
    )

    situation = {"people": {}, "spm_units": {}, "tax_units": {}, "households": {}}
    withheld_months = (1, 8, 6, 12)
    for index, month in enumerate(withheld_months):
        unit = str(index)
        members = [unit + suffix for suffix in ("parent", "older", "younger")]
        situation["people"][members[0]] = {
            "age": {2025: 35},
            "employment_income_before_lsr": {2025: 1_477 * 12},
        }
        for child, age in zip(members[1:], (8, 5), strict=True):
            situation["people"][child] = {
                "age": {2025: age},
                "is_tax_unit_dependent": {2025: True},
            }
        situation["spm_units"][unit] = {
            "members": members,
            "is_tanf_enrolled": {2025: True},
            "takes_up_tanf_if_eligible": {2025: True},
            "oh_owf_budget_confirmed": {f"2025-{month:02}": True},
        }
        situation["tax_units"][unit] = {"members": members}
        situation["households"][unit] = {"members": members, "state_code": {2025: "OH"}}

    sim = Simulation(situation=situation)
    units = sim.populations["spm_unit"]
    months = period("2025").get_subperiods("month")

    def monthly_cash():
        return np.array(
            [
                unit_income(units, month, sim.tax_benefit_system.parameters, "tanf")
                for month in months
            ]
        )

    # ACT 295 gives $623 - ($1,477 - $250) / 2 = $9.50. Average the 11 paid
    # months under 7 CFR 273.10(c)(2)(i), (3)(i): 11 x $9.50 / 12 = $8.7083.
    cash = monthly_cash()
    expected = np.full((12, len(withheld_months)), 104.50 / 12)
    np.testing.assert_allclose(cash, expected)
    np.testing.assert_allclose(cash.sum(axis=0), 104.50)
    sim.set_input("tanf", 2025, np.full(len(withheld_months), 120))
    np.testing.assert_allclose(monthly_cash(), 10)
