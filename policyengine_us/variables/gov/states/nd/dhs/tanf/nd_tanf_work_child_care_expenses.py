from policyengine_us.model_api import *


def deductible_child_care(spm_unit, period):
    """The cost of child care that the state takes off: only if CCAP pays no part."""
    expenses = max_(spm_unit("nd_tanf_work_child_care_expenses", period), 0)
    return where(spm_unit("nd_ccap", period) <= 0, expenses, 0)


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
        "assistance. Leave out costs that are reimbursed. The deduction applies "
        "only when the family gets no Child Care Assistance Program payment "
        "(nd_ccap) for the month. A family that chooses the TANF deduction "
        "instead enters 0 in nd_ccap. That entry sets nd_ccap to 0 for every family "
        "in the run without an entry, so enter it for each of them. If a stepparent "
        "is the only one with earnings, the cost comes off the stepparent's income "
        "(nd_tanf_stepparent_income). Before April "
        "2026 the state capped the deduction at the CCAP rate, and the model "
        "deducts nothing."
    )

    def formula(spm_unit, period, parameters):
        # Without a formula, an entry would carry over to later months.
        return spm_unit.filled_array(0)
