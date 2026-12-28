from policyengine_us.model_api import *


def deductible_child_care(spm_unit, period):
    """The cost of child care that the state takes off: only if CCAP pays no part."""
    expenses = max_(spm_unit("nd_tanf_work_child_care_expenses", period), 0)
    answer = spm_unit("nd_tanf_ccap_pays_for_care", period)
    answers = answer.possible_values
    ccap_pays = where(
        answer == answers.NOT_STATED,
        spm_unit("nd_ccap", period) > 0,
        answer == answers.PAYS,
    )
    return where(ccap_pays, 0, expenses)


def stepparent_pays_child_care(person, period, stepparent, outside):
    """Whether each person is a stepparent and the only one with earnings.

    Only care that somebody needs because of a job counts (400-19-55-30-10). So the
    stepparent pays for it if nobody else in the TANF household has earnings. An adult
    outside the household doesn't matter.
    """
    earns = person("tanf_gross_earned_income", period) > 0
    stepparent_earns = earns & stepparent
    somebody_else_earns = person.spm_unit.any(earns & ~stepparent & ~outside)
    only_one = person.spm_unit.sum(stepparent_earns) == 1
    return stepparent_earns & only_one & ~somebody_else_earns


class nd_tanf_work_child_care_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "Work-related child care costs claimed for North Dakota TANF"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=39",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_10.htm",
    )
    documentation = (
        "Verified cost, in the month of care, that an employed caretaker relative "
        "pays from their own funds for a child in the household who receives "
        "assistance. Exclude reimbursable costs, providers excluded by section "
        "75-02-01.2-53 and costs paid by an ineligible caretaker who is not "
        "legally responsible. Any payment by the Child Care Assistance Program "
        "(CCAP) for the month rules out the deduction. Say in "
        "nd_tanf_ccap_pays_for_care whether it pays. Without an answer, the "
        "modeled benefit (nd_ccap) decides. A 0 entered in nd_ccap counts as no "
        "payment too, but it sets nd_ccap to 0 for every family in the run "
        "without an entry. A 0 in child_care_subsidies or "
        "nd_child_care_subsidies doesn't change TANF. If a stepparent "
        "is the only one with earnings, the cost comes off the stepparent's income "
        "(nd_tanf_stepparent_income). Before April "
        "2026 the state capped the deduction at the CCAP rate, and the model "
        "deducts nothing."
    )

    def formula(spm_unit, period, parameters):
        # Without a formula, an entry would carry over to later months.
        return spm_unit.filled_array(0)
