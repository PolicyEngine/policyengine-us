from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ut.dwf.fep.income.ut_fep_child_support_deduction import (
    cents,
    support_cents,
)


class ut_fep_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah Family Employment Program"
    definition_period = MONTH
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter3/C35A-3-P3_1800010118000101.pdf#page=1",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=212",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/600_Issuances_and_Payments/610-3_Issuance_Determination_-_Financial.htm",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("ut_fep_demographic_eligible", period)
        income_eligible = spm_unit("ut_fep_income_eligible", period)
        resource_eligible = spm_unit("ut_fep_resources_eligible", period)
        payment_standard = spm_unit("ut_fep_payment_standard", period)
        if period.start.date >= date(2013, 11, 1):
            # DWS 610-3, Minimum Payment. Test the unrounded award.
            payable = (
                payment_income_cents(spm_unit, period, parameters)
                <= (payment_standard - 1) * 100
            )
        else:
            payable = spm_unit("ut_fep_countable_income", period) <= payment_standard
        return demographic_eligible & income_eligible & resource_eligible & payable


def payment_income_cents(spm_unit, period, parameters):
    """Keep source cents, half-cent disregards and prorated support until issuance."""
    sim = spm_unit.simulation
    if has_input_for_period(sim, "ut_fep_countable_income", period):
        return cents(spm_unit("ut_fep_countable_income", period))
    person = spm_unit.members
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    unearned = source_cents(person, period, sources.unearned, "unearned")
    # R986-200-205(2)(a): an SSI recipient's unearned income doesn't count.
    unearned = where(
        person("ut_fep_gross_unearned_income_person", period) == 0, 0, unearned
    )
    if has_input_for_period(sim, "ut_fep_countable_earned_income", period):
        earned = cents(spm_unit("ut_fep_countable_earned_income", period))
    else:
        earned = earned_cents(spm_unit, period, parameters, sources.earned)
    if has_input_for_period(sim, "ut_fep_child_support_deduction", period):
        support = cents(spm_unit("ut_fep_child_support_deduction", period))
    else:
        support = support_cents(spm_unit, period, parameters)
    return earned + spm_unit.sum(unearned) - support


def source_cents(person, period, sources, kind):
    # An entered total replaces its components. Otherwise recover each
    # source separately before the model stores a float32 TANF total.
    gross = f"ut_fep_gross_{kind}_income_person"
    for name in (gross, f"tanf_gross_{kind}_income"):
        if has_input_for_period(person.simulation, name, period):
            return cents(person(name, period))
    total = np.zeros(person.count)
    for source in sources:
        total += cents(person(source, period))
    return total


def earned_cents(spm_unit, period, parameters, sources):
    person = spm_unit.members
    fep = parameters(period).gov.states.ut.dwf.fep
    p = fep.income.deductions
    after = "ut_fep_earned_income_after_work_expense"
    if has_input_for_period(person.simulation, after, period):
        earnings = cents(person(after, period))
    else:
        gross = "ut_fep_gross_earned_income"
        if has_input_for_period(person.simulation, gross, period):
            wages = cents(person(gross, period))
        else:
            wages = source_cents(person, period, sources, "earned")
            # Respect the child earnings exclusion in gross income.
            wages = where(person(gross, period) == 0, 0, wages)
        earnings = max_(wages - 100 * p.work_expense_allowance.amount, 0)

    # Apply the same student exclusion as ut_fep_countable_earned_income
    # before reducing earnings, without storing a single-precision subtotal.
    child = person("ut_fep_child_for_income", period)
    hours = person("ut_fep_student_work_hours", period)
    known = (hours > 0) | (
        (hours == 0) & person("ut_fep_student_worked_zero_hours", period)
    )
    student = (
        person("ut_fep_child_in_full_time_education", period)
        | (person("age_in_month", period) >= fep.eligibility.child_age_limit)
        | (
            person("ut_fep_child_in_qualifying_part_time_education", period)
            & known
            & (hours < p.student_work_hours_limit)
        )
    )
    return spm_unit.sum(where(child & student, 0, earnings)) * (
        1 - p.earned_income_disregard.rate
    )
