"""A reform repeals an above-the-line deduction by taking it off the federal list,
gov.irs.ald.deductions. Everything else that read the deduction has to follow,
except a state whose law gives the deduction itself."""

import pytest

from policyengine_core.periods import instant
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.reforms.congress.watca.working_americans_tax_cut_act import (
    watca_reform_object,
)
from policyengine_us.reforms.crfb.agi_surtax import agi_surtax_reform_object
from policyengine_us.system import system
from policyengine_us.tools.general import ABOVE_THE_LINE_INPUTS

YEAR = 2026
DEDUCTIONS = list(system.parameters.gov.irs.ald.deductions(f"{YEAR}-01-01"))
REPEALED = [name for name in DEDUCTIONS if name != "loss_ald"]


def edit(parameters):
    start = instant(f"{YEAR}-01-01")
    parameters.gov.irs.ald.deductions.update(start=start, value=["loss_ald"])
    parameters.gov.contrib.crfb.surtax.increased_base.in_effect.update(
        start=start, value=True
    )
    return parameters


class repeal(Reform):
    """Repeals every above-the-line deduction but the one for losses, and adds the
    two reforms whose own income measures add deductions back."""

    def apply(self):
        self.modify_parameters(edit)
        agi_surtax_reform_object.apply(self)
        watca_reform_object.apply(self)


# One household in each state: a parent, a child in some, and the amounts.
SELF_EMPLOYED = {"self_employment_income": 30_000}
HOUSEHOLDS = {
    "AL": {
        "employment_income": 60_000,
        "traditional_ira_contributions": 5_000,
        "alimony_expense": 3_600,
        "divorce_year": 2010,
        "health_savings_account_ald": 2_000,
        "early_withdrawal_penalty": 100,
    },
    "AZ": {
        "employment_income": 60_000,
        "child": {
            "age": 8,
            "unreimbursed_adoption_expenses": 2_500,
            "adopted_this_year": True,
        },
    },
    "CA": {"employment_income": 60_000, "health_savings_account_ald": 2_000},
    # Interest keeps AGI above the WATCA exemption ($64,400) without raising
    # the earned income limit. Both credits fit within the resulting tax.
    "CA care": {
        "self_employment_income": 2_000,
        "taxable_interest_income": 70_000,
        "child": {"age": 8},
        "tax_unit_childcare_expenses": 3_000,
    },
    "HI": {"employment_income": 40_000, "student_loan_interest": 2_000},
    "IL": {
        "age": 70,
        "taxable_interest_income": 9_000,
        "us_bonds_for_higher_ed": 700,
    },
    "MN": {"employment_income": 40_000, "health_savings_account_ald": 2_000},
    "MS": {
        "employment_income": 60_000,
        **SELF_EMPLOYED,
        "health_savings_account_ald": 2_000,
        "alimony_expense": 3_600,
        "divorce_year": 2010,
        "early_withdrawal_penalty": 100,
    },
    "MT": {
        "age": 70,
        "taxable_interest_income": 9_000,
        "us_govt_interest_person": 1_000,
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
        "taxable_interest_income": 600,
        "early_withdrawal_penalty": 100,
        "alimony_expense": 3_600,
        "divorce_year": 2010,
    },
    "OK": {"self_employment_income": 6_000, "child": {"age": 8}},
    "VT": {"employment_income": 60_000, "student_loan_interest": 2_000},
    # Income that phases out part of the deduction, more so in Wisconsin.
    "WI": {
        "employment_income": 90_000,
        "student_loan_interest": 2_000,
        "wi_schedule_i_adjustment": 2_000,
    },
    # Contributions, in the states that add back what was deducted.
    "MN self-employed": {
        **SELF_EMPLOYED,
        "self_employed_pension_contributions": 3_000,
    },
    "UT self-employed": {
        "age": 70,
        **SELF_EMPLOYED,
        "traditional_ira_contributions": 2_000,
        "self_employed_pension_contributions": 3_000,
    },
    # Every deduction with a formula, in a state with no income tax.
    "TX": {
        "employment_income": 60_000,
        "net_operating_loss_carryforward_after_2017": 1_000,
        **SELF_EMPLOYED,
        "educator_expense": 250,
        "student_loan_interest": 1_000,
        "alimony_expense": 3_600,
        "divorce_year": 2010,
        "traditional_ira_contributions": 2_000,
        "self_employed_pension_contributions": 3_000,
        "self_employed_health_insurance_premiums": 1_500,
    },
    # Exclusions that federal income measures add back.
    "TX exclusions": {
        "employment_income": 60_000,
        "taxable_interest_income": 9_000,
        "us_bonds_for_higher_ed": 700,
        "puerto_rico_income": 20_000,
        "specified_possession_income": 4_000,
    },
    # Contributions that the AGI surtax's expanded base adds back.
    "TX contributions": {
        "employment_income": 150_000,
        "traditional_ira_contributions": 7_000,
        "health_savings_account_ald": 2_000,
    },
}


def situation():
    entities = ("people", "tax_units", "spm_units", "families", "households")
    result = {entity: {} for entity in (*entities, "marital_units")}
    for place, amounts in HOUSEHOLDS.items():
        amounts = {"age": 40, **amounts}
        members = [place]
        if child := amounts.pop("child", None):
            members.append(f"{place} child")
            result["people"][members[1]] = {k: {YEAR: v} for k, v in child.items()}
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


@pytest.mark.parametrize(
    "place, income",
    [
        ("MN self-employed", "mn_homestead_credit_refund_household_income"),
        ("UT self-employed", "ut_homeowner_renter_relief_household_income"),
    ],
)
def test_a_state_adds_back_only_contributions_that_were_deducted(change, place, income):
    """The repeal also ends the deduction for half of self-employment tax,
    which neither state ever added back."""
    self_employment_tax, _ = change("self_employment_tax_ald", place)
    before, after = change(income, place)
    assert after - before == pytest.approx(self_employment_tax, abs=0.02)


@pytest.mark.parametrize(
    "income",
    [
        "agi_plus_section_911_931_933_exclusions",
        "medicare_irmaa_tax_year_magi",
        "social_security_cola_means_test_magi",
    ],
)
def test_a_federal_measure_counts_an_ended_exclusion_once(change, income):
    before, after = change("adjusted_gross_income", "TX exclusions")
    assert after - before == pytest.approx(24_700, abs=0.01)
    before, after = change(income, "TX exclusions")
    # The first measure never added the savings bond exclusion back.
    ended = 700 if income.startswith("agi_plus") else 0
    assert after - before == pytest.approx(ended, abs=0.01)


def test_reforms_that_add_deductions_back_count_them_once(simulations):
    _, simulation = simulations
    places = list(HOUSEHOLDS)
    # The wages of 60,000 already hold the 24,000 that was excluded, so with
    # the 9,000 of interest the income is 69,000. Adding the exclusions back
    # would count them twice, for 93,000.
    magi = simulation.calculate("watca_alternative_tax_magi", YEAR)
    assert magi[places.index("TX exclusions")] == pytest.approx(69_000, abs=0.01)
    # 1% of the 50,000 by which wages of 150,000 exceed 100,000.
    surtax = simulation.calculate("agi_surtax", YEAR)
    assert surtax[places.index("TX contributions")] == pytest.approx(500, abs=0.01)


def test_alabama_ends_only_the_deductions_its_law_ties_to_the_federal_ones(change):
    """Ala. Code 40-18-15(a)(11) and (17) allow IRA contributions and alimony as
    federal law does. Health savings accounts and early withdrawal penalties
    have their own rules."""
    before, after = change("al_agi", "AL")
    assert before == pytest.approx(60_000 - 5_000 - 3_600 - 2_000 - 100, abs=0.01)
    assert after == pytest.approx(60_000 - 2_000 - 100, abs=0.01)


def test_mississippi_ends_only_the_alimony_deduction(change):
    """Miss. Code Ann. 27-7-15(2)(e) follows the federal rules on whether alimony
    is deductible. The other deductions have rules of their own."""
    before, after = change("ms_agi_adjustments", "MS")
    # Health savings account, penalty and half of the tax on 92.35% of 30,000
    # at 15.3%.
    others = 2_000 + 100 + 2_119.43
    assert before == pytest.approx(others + 3_600, abs=0.01)
    assert after == pytest.approx(others, abs=0.01)


@pytest.mark.parametrize(
    "place, deduction, amount",
    [
        ("AZ", "az_adoption_expense_subtraction", 2_500),
        ("NJ", "nj_early_withdrawal_penalty_offset", 100),
        ("NJ", "nj_alimony_deduction", 3_600),
    ],
)
def test_a_state_keeps_a_deduction_its_own_law_gives(change, place, deduction, amount):
    before, after = change(deduction, place)
    assert before == after == pytest.approx(amount, abs=0.01)


def test_vermont_subtracts_the_student_loan_interest_no_longer_deducted(change):
    """32 V.S.A. 5811(21)(B)(vi) subtracts the interest that federal income
    still includes."""
    before, after = change("vt_student_loan_interest_subtraction", "VT")
    assert before == 0
    assert after == pytest.approx(2_000, abs=0.01)


def test_montana_subtracts_us_interest_no_longer_excluded(change):
    """MCA 15-30-2120(3)(b)(i) takes U.S. interest out of federal income, which
    after the repeal holds the 700 that was excluded."""
    before, after = change("mt_us_govt_interest_subtraction", "MT")
    assert before == pytest.approx(300, abs=0.01)
    assert after == pytest.approx(1_000, abs=0.01)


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


def test_child_care_earnings_follow_the_allowed_deduction(change):
    # 2,000 - 2,000 * 0.9235 * 0.153 / 2 = 1,858.70 before repeal.
    # filer_adjusted_earnings adds up adjusted_earnings over the filers.
    names = ("adjusted_earnings", "filer_adjusted_earnings", "ca_adjusted_earnings")
    for name in names:
        assert change(name, "CA care") == pytest.approx((1_858.70, 2_000), abs=0.01)
    # Earnings bind below the $3,000 expense cap. Both AGIs give a 35% rate.
    assert change("cdcc", "CA care") == pytest.approx((650.55, 700), abs=0.01)
