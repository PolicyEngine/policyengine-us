"""A reform repeals an above-the-line deduction by taking it off the federal list,
gov.irs.ald.deductions. Everything else that read the deduction has to follow,
except a state whose law gives the deduction itself."""

import pytest

from policyengine_core.periods import instant
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.tools.general import ABOVE_THE_LINE_INPUTS

YEAR = 2026
DEDUCTIONS = list(system.parameters.gov.irs.ald.deductions(f"{YEAR}-01-01"))
REPEALED = [name for name in DEDUCTIONS if name != "loss_ald"]


def edit(parameters):
    parameters.gov.irs.ald.deductions.update(
        start=instant(f"{YEAR}-01-01"), value=["loss_ald"]
    )
    return parameters


class repeal(Reform):
    """Repeals every above-the-line deduction but the one for losses."""

    def apply(self):
        self.modify_parameters(edit)


# One household in each state: a parent, a child in some, and the amounts.
SELF_EMPLOYED = {"self_employment_income": 30_000}
HOUSEHOLDS = {
    "CA": {"employment_income": 60_000, "health_savings_account_ald": 2_000},
    "HI": {"employment_income": 40_000, "student_loan_interest": 2_000},
    "IL": {
        "age": 70,
        "taxable_interest_income": 9_000,
        "us_bonds_for_higher_ed": 700,
    },
    "MN": {"employment_income": 40_000, "health_savings_account_ald": 2_000},
    "MT": {
        "age": 70,
        "taxable_interest_income": 9_000,
        "us_bonds_for_higher_ed": 700,
    },
    "ND": {
        "age": 70,
        "taxable_interest_income": 9_000,
        "us_bonds_for_higher_ed": 700,
    },
    "NJ": {
        **SELF_EMPLOYED,
        "health_insurance_premiums_without_medicare_part_b": 3_000,
        "self_employed_health_insurance_premiums": 3_000,
        "other_medical_expenses": 5_000,
    },
    "OK": {"self_employment_income": 6_000, "child": True},
    # Income that phases out part of the deduction, more so in Wisconsin.
    "WI": {
        "employment_income": 90_000,
        "student_loan_interest": 2_000,
        "wi_schedule_i_adjustment": 2_000,
    },
    # Contributions, in a state that adds back what was deducted.
    "MN self-employed": {
        **SELF_EMPLOYED,
        "self_employed_pension_contributions": 3_000,
    },
    # Every deduction with a formula, in a state with no income tax.
    "TX": {
        "employment_income": 60_000,
        **SELF_EMPLOYED,
        "educator_expense": 250,
        "student_loan_interest": 1_000,
        "alimony_expense": 3_600,
        "divorce_year": 2010,
        "traditional_ira_contributions": 2_000,
        "self_employed_pension_contributions": 3_000,
        "self_employed_health_insurance_premiums": 1_500,
    },
}


def situation():
    entities = ("people", "tax_units", "spm_units", "families", "households")
    result = {entity: {} for entity in (*entities, "marital_units")}
    for place, amounts in HOUSEHOLDS.items():
        amounts = {"age": 40, **amounts}
        members = [place]
        if amounts.pop("child", False):
            members.append(f"{place} child")
            result["people"][members[1]] = {"age": {YEAR: 8}}
        unit = {
            name: {YEAR: amounts.pop(name)}
            for name in list(amounts)
            if system.variables[name].entity.key == "tax_unit"
        }
        result["people"][place] = {k: {YEAR: v} for k, v in amounts.items()}
        for entity in entities[1:]:
            result[entity][place] = {"members": members}
        result["tax_units"][place].update(unit)
        result["households"][place]["state_code"] = {YEAR: place[:2]}
        for member in members:
            result["marital_units"][member] = {"members": [member]}
    return result


@pytest.fixture(scope="module")
def simulations():
    return (
        Simulation(situation=situation()),
        Simulation(situation=situation(), tax_benefit_system=repeal(system)),
    )


@pytest.fixture(scope="module")
def change(simulations):
    """How much the repeal changes a variable, for one household."""

    def calculate(variable, place):
        before, after = (
            simulation.calculate(variable, YEAR, map_to="tax_unit")
            for simulation in simulations
        )
        index = list(HOUSEHOLDS).index(place)
        return float(before[index]), float(after[index])

    return calculate


def test_inputs_with_no_formula_are_named():
    """These can't become zero by themselves, so a formula that adds one back
    to federal income has to check the list."""
    history = system.parameters.gov.irs.ald.deductions
    ever = {name for value in history.values_list for name in value.value}
    variables = (system.variables[name] for name in ever)
    inputs = {variable.name for variable in variables if variable.is_input_variable()}
    assert inputs == set(ABOVE_THE_LINE_INPUTS)


def test_a_repealed_deduction_is_zero_and_income_rises_by_it(change):
    formulas = [name for name in REPEALED if name not in ABOVE_THE_LINE_INPUTS]
    total = 0
    for name in formulas:
        before, after = change(name, "TX")
        assert before > 0, name
        assert after == 0, name
        total += before
    before, after = change("adjusted_gross_income", "TX")
    assert after - before == pytest.approx(total, abs=0.02)


def test_the_child_tax_credit_still_counts_self_employment_tax(change):
    """26 U.S.C. 24(d)(2)(A)(ii) counts the half that section 164(f) deducts."""
    before, after = change("refundable_ctc_self_employment_tax", "TX")
    tax, _ = change("self_employment_tax", "TX")
    assert before == after == pytest.approx(tax / 2, abs=0.01)


@pytest.mark.parametrize(
    "place, income",
    [
        ("CA", "ca_agi"),
        ("IL", "il_scretd_household_income"),
        ("MN", "mn_homestead_credit_refund_household_income"),
        ("MT", "mt_elderly_homeowner_or_renter_credit_gross_household_income"),
    ],
)
def test_a_state_that_added_the_deduction_back_counts_the_same_income(
    change, place, income
):
    before, after = change("adjusted_gross_income", place)
    assert after > before
    before, after = change(income, place)
    assert before > 0
    assert after == pytest.approx(before, abs=0.01)


def test_minnesota_adds_back_only_contributions_that_were_deducted(change):
    """The repeal also ends the deduction for half of self-employment tax,
    which Minnesota never added back."""
    self_employment_tax, _ = change("self_employment_tax_ald", "MN self-employed")
    before, after = change(
        "mn_homestead_credit_refund_household_income", "MN self-employed"
    )
    assert after - before == pytest.approx(self_employment_tax, abs=0.01)


def test_north_dakota_counts_income_no_longer_excluded(change):
    before, after = change("nd_renters_refund_income", "ND")
    assert after - before == pytest.approx(700, abs=0.01)


def test_hawaii_has_no_student_loan_deduction_of_its_own(change):
    before, after = change("hi_student_loan_interest_deduction", "HI")
    assert before > 0
    assert after == 0
    assert change("hi_student_loan_interest_adjustment", "HI")[1] == 0


def test_wisconsin_has_no_student_loan_deduction_to_adjust(change):
    name = "wi_itemized_deduction_credit_student_loan_interest_adjustment"
    before, after = change(name, "WI")
    assert before < 0
    assert after == 0


def test_new_jersey_keeps_its_own_health_insurance_deduction(change):
    """N.J.S.A. 54A:3-5 gives it, and 54A:3-3(c)(3) keeps the same premiums out
    of medical expenses, which count above 2% of income."""
    income, _ = change("nj_agi", "NJ")
    before, after = change("nj_medical_expense_deduction", "NJ")
    assert before == pytest.approx(3_000 + 5_000 - 0.02 * income, abs=0.01)
    assert after == pytest.approx(before, abs=0.01)


def test_oklahoma_keeps_the_2020_measure_of_earned_income(change):
    """68 O.S. 2357.43 computes the credit under the rules for 2020."""
    before, after = change("eitc_earned_income", "OK")
    assert after > before
    for name in ("ok_federal_eitc_earned_income", "ok_federal_eitc"):
        before, after = change(name, "OK")
        assert before > 0
        assert after == pytest.approx(before, abs=0.01)
