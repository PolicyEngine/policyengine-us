from policyengine_us.model_api import *


class ga_snap_actual_utility_expense(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Georgia SNAP countable average actual utility expense"
    defined_for = StateCode.GA
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/snap/3617/#actual-utilities",
        "https://pamms.dhs.ga.gov/dfcs/snap/3635/",
    )

    def formula(spm_unit, period, parameters):
        # Section 3617 averages verified bills from the previous 12 months.
        # The model holds one amount a year for each utility, so the benefit
        # year's amount stands in for those bills: read for a month, it is the
        # 12-month average. Reported expenses are treated as verified. Chart
        # 3617.2: "If the actual expense is not verified, do not allow the
        # deduction". A separately billed excess non-heating charge, which
        # earns the limited standard allowance instead, cannot be identified.
        expenses = parameters(period).gov.states.ga.dfcs.snap.actual_utility_expenses
        average = 0
        for expense in expenses:
            cost = max_(0, spm_unit(expense, period))
            if expense == "pre_subsidy_electricity_expense":
                # The unit pays the bill net of the Georgia Power discount.
                discount = spm_unit("ga_power_iqd_spm_unit", period)
                cost = max_(0, cost - discount)
            average = average + cost

        # 7 CFR 273.11(c)(2)(iii) and section 3635 leave out an ineligible
        # member's share of an actual shelter expense paid by or billed to
        # that member. No input identifies who pays the bill, so it follows
        # the same per capita payer assumption as rent.
        return average * spm_unit("snap_expense_counted_share", period)
