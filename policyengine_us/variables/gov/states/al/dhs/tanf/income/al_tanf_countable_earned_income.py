from policyengine_us.model_api import *


def _monthly_amount(amount):
    """Recover annual cents without dropping fractions of a monthly cent."""
    scale = MONTHS_IN_YEAR * 100
    return np.rint(amount.astype(np.float64) * scale) / scale


class al_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama TANF countable earned income"
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=24",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        # Per Ala. Admin. Code r. 660-2-2-.30(2) (effective 05/15/2022), earned
        # income deductions are: (a) disregard all earnings from timely reported
        # new employment for the first twelve months, then thereafter (b) deduct
        # the first 30% of gross earnings, and (c) child care / incapacitated
        # adult care costs.
        #
        # The 12-month new-employment disregard in (a) depends on how long each
        # earner has held their current job, which is not available in the input
        # data, so it is not modeled here; this assumes established (>12-month)
        # employment, under which only the 30% work expense and care-cost
        # deductions in (b) and (c) apply.
        p = parameters(period).gov.states.al.dhs.tanf.income
        person = spm_unit.members
        wages = _monthly_amount(person("tanf_gross_earned_income", period))
        # Manual §3115(B)(1) rounds each earner's deduction to cents.
        cents = np.round(wages * p.work_expense_rate * 100, 6)
        deductions = np.sign(cents) * np.floor(np.abs(cents) + 0.5) / 100
        gross_earned = spm_unit.sum(wages)
        work_expense = spm_unit.sum(deductions)
        # Per r. 660-2-2-.30(2)(c), the cost (on an as-paid basis) of child
        # care or care for an incapacitated adult living in the same home
        # and receiving FA is deducted from earned income, with no cap.
        childcare_expenses = _monthly_amount(spm_unit("childcare_expenses", period))
        adult_care_expenses = spm_unit.sum(
            _monthly_amount(person("care_expenses", period))
        )
        return max_(
            gross_earned - work_expense - childcare_expenses - adult_care_expenses,
            0,
        )
