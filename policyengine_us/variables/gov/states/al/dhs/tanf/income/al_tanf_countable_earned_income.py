from policyengine_us.model_api import *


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
        person_gross_earned = person("tanf_gross_earned_income", period)
        # Recover exact annual-cent/12 precision from float32 monthly storage
        # (preserving both exact monthly cents and repeating annual/12 values)
        # before computing each earner's work expense deduction rounded to the
        # nearest cent per DHR Public Assistance Payment Manual §3115(B)(1).
        person_gross_clean = (
            np.round(person_gross_earned.astype(np.float64) * 12, 2) / 12
        )
        raw_work_expense = person_gross_clean * float(p.work_expense_rate)
        person_work_expense = (
            np.sign(raw_work_expense)
            * np.floor(np.round(np.abs(raw_work_expense) * 100, 6) + 0.5)
            / 100
        )
        gross_earned = spm_unit.sum(person_gross_clean)
        work_expense = spm_unit.sum(person_work_expense)
        # Per r. 660-2-2-.30(2)(c), the cost (on an as-paid basis) of child
        # care or care for an incapacitated adult living in the same home
        # and receiving FA is deducted from earned income, with no cap.
        childcare_expenses = (
            np.round(
                spm_unit("childcare_expenses", period).astype(np.float64) * 12,
                2,
            )
            / 12
        )
        adult_care_expenses = (
            np.round(
                add(spm_unit, period, ["care_expenses"]).astype(np.float64) * 12,
                2,
            )
            / 12
        )
        return max_(
            gross_earned - work_expense - childcare_expenses - adult_care_expenses,
            0,
        )
