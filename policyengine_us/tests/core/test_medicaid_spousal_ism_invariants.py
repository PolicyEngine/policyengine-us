"""Check Medicaid's two couple budgets across generated months of in-kind support.

An independent monthly calculation of 20 CFR 416.1163(d)(2) and POMS SI
01320.150 B.1 gives the couple's countable income. YAML checks worked cases;
this test covers combinations of support months and incomes that YAML cannot
enumerate, with one vectorized Simulation per draw on the shared system.
"""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation
from policyengine_us.system import system


YEAR = 2026
INDIVIDUAL_FBR = 994
COUPLE_FBR = 1_491
TOLERANCE = 0.05
# Nebraska and Texas count in-kind support; Massachusetts and Florida leave it
# out. Nebraska and Massachusetts budget a couple together in both pathways.
# Texas and Florida use SSI's deeming threshold.
STATES = ("NE", "MA", "TX", "FL")


def _countable(earned, unearned):
    unused_general = np.maximum(20 - unearned, 0)
    return (
        np.maximum(unearned - 20, 0) + np.maximum(earned - 65 - unused_general, 0) / 2
    )


def _situation(rows):
    groups = ("tax_units", "households", "marital_units", "families", "spm_units")
    situation = {plural: {} for plural in ("people", *groups)}
    for index, (state, own_earned, own_unearned, earned, unearned, months) in enumerate(
        rows
    ):
        claimant, spouse = f"c{index}", f"s{index}"
        situation["people"][claimant] = {
            "age": {YEAR: 70},
            "employment_income": {YEAR: own_earned * 12},
            "taxable_pension_income": {YEAR: own_unearned * 12},
            "takes_up_medicare_if_eligible": {YEAR: False},
            "ssi_receives_outside_shelter_support": {
                f"{YEAR}-{month:02}": month <= months for month in range(1, 13)
            },
        }
        situation["people"][spouse] = {
            "age": {YEAR: 50},
            "employment_income": {YEAR: earned * 12},
            "taxable_pension_income": {YEAR: unearned * 12},
        }
        for plural in groups:
            situation[plural][f"u{index}"] = {"members": [claimant, spouse]}
        situation["households"][f"u{index}"]["state_code"] = {YEAR: state}
    return situation


@settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    incomes=st.lists(
        st.tuples(
            st.integers(0, 1_500),
            st.integers(0, 600),
            st.integers(0, 3_000),
            st.integers(0, 900),
            st.integers(0, 12),
        ),
        min_size=2,
        max_size=2,
    )
)
def test_couple_budgets_apply_one_general_exclusion_each_month(incomes):
    # Fixed rows: the wage-only and pension-only cases with part-year support,
    # and both sides of the applicant's $20 exclusion.
    incomes = [
        *incomes,
        (0, 0, 2_000, 0, 3),
        (0, 0, 0, 400, 6),
        (0, 19, 2_000, 15, 7),
        (0, 21, 2_000, 15, 7),
        (0, 0, 0, 497, 12),
    ]
    rows = [(state, *income) for state in STATES for income in incomes]
    # Raise each income by $10. Past SSI's deeming threshold SSI values the
    # support at less, so countable income can fall there and only the amounts
    # are compared.
    steps, crosses = [], []
    for coordinate in range(1, 5):
        for row in rows:
            raised = list(row)
            raised[coordinate] += 10
            steps.append(tuple(raised))
            crosses.append((row[3] + row[4] > 497) != (raised[3] + raised[4] > 497))
    crosses = np.array(crosses)
    everyone = rows + steps
    simulation = Simulation(situation=_situation(everyone), tax_benefit_system=system)

    state = np.array([row[0] for row in everyone])
    own_earned, own_unearned, earned, unearned, months = np.array(
        [row[1:] for row in everyone], dtype=float
    ).T
    deemed = earned + unearned > COUPLE_FBR - INDIVIDUAL_FBR
    support = np.where(deemed, COUPLE_FBR / 6 + 10, INDIVIDUAL_FBR / 3 + 20)
    support = np.where(np.isin(state, ["MA", "FL"]), 0, support)
    includes_spouse = deemed | np.isin(state, ["NE", "MA"])
    pooled_earned = own_earned + includes_spouse * earned
    pooled_unearned = own_unearned + includes_spouse * unearned
    expected = months * _countable(pooled_earned, pooled_unearned + support) + (
        12 - months
    ) * _countable(pooled_earned, pooled_unearned)

    optional = simulation.calculate(
        "medicaid_optional_senior_or_disabled_countable_income", YEAR
    )[0::2]
    medically_needy = (
        simulation.calculate(
            "medicaid_medically_needy_ssi_countable_income_monthly", YEAR
        )
        + simulation.calculate("medicaid_medically_needy_income_from_spouse", YEAR)
    )[0::2]
    for budget in (optional, medically_needy):
        np.testing.assert_allclose(budget, expected, rtol=0, atol=TOLERANCE)

        base = np.tile(budget[: len(rows)], 4)
        assert np.all((budget[len(rows) :] >= base - TOLERANCE) | crosses)


def test_support_changes_nothing_in_states_that_leave_it_out():
    counts = system.parameters(
        f"{YEAR}-01-01"
    ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.counts_in_kind_support
    states = [state for state in counts if len(state) == 2 and not counts[state]]
    assert states
    # Months of support, and the applicant's and spouse's wages and pensions. The
    # spouse is below SSI's deeming threshold in the third. A month's share of the
    # last three isn't a whole cent, so any rounding left by the support would show.
    incomes = [
        (0, 0, 0, 2_000),
        (100, 10, 2_000, 0),
        (0, 0, 0, 400),
        (0, 5, 900, 300),
        (0, 0, 0, 21_502 / 12),
        (0, 239.95 / 12, 0, 2_000),
        (557 / 12, 191 / 12, 5_225 / 12, 9_415 / 12),
    ]
    rows = [
        (state, *income, months)
        for months in (0, 12, 5)
        for state in states
        for income in incomes
    ]
    simulation = Simulation(situation=_situation(rows), tax_benefit_system=system)
    for variable in (
        "medicaid_optional_senior_or_disabled_countable_income",
        "medicaid_medically_needy_ssi_countable_income_monthly",
        "medicaid_medically_needy_income_from_spouse",
    ):
        without, *with_support = np.split(simulation.calculate(variable, YEAR)[0::2], 3)
        for amount in with_support:
            np.testing.assert_array_equal(amount, without)
