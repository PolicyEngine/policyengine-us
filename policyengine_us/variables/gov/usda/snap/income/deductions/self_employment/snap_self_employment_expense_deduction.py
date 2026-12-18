from policyengine_us.model_api import *


class snap_self_employment_expense_deduction(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    documentation = (
        "Self-employment income deduction for calculating SNAP benefit amount"
    )
    label = "SNAP self-employment expense deduction"
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(9)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)",
        "https://pamms.dhs.ga.gov/dfcs/snap/3425/",
    )

    def formula(spm_unit, period, parameters):
        self_employment_income = add(
            spm_unit, period, ["snap_gross_self_employment_income_person"]
        )
        expenses = spm_unit("snap_self_employment_income_expense", period)
        p = parameters(period).gov.usda.snap.income.deductions.self_employment
        state_code = spm_unit.household("state_code", period)
        income_percentage = max_(p.rate[state_code], 0)
        # Some states allow the percentage deduction only to households that
        # establish at least one allowable cost of doing business.
        has_cost = spm_unit("snap_self_employment_has_allowable_cost", period)
        # The condition can start mid-year (Georgia's in October 2021), so
        # count the share of the year's months in which it applies.
        months = [period.first_month.offset(i, MONTH) for i in range(MONTHS_IN_YEAR)]
        monthly = [
            parameters(month).gov.usda.snap.income.deductions.self_employment
            for month in months
        ]
        requires_cost_share = (
            sum(
                p_month.standard_deduction_requires_cost[state_code].astype(float)
                for p_month in monthly
            )
            / MONTHS_IN_YEAR
        )
        allowed_share = where(has_cost, 1, 1 - requires_cost_share)
        percentage_based_amount = (
            income_percentage * self_employment_income * allowed_share
        )
        # Take the larger of the income percentage and expenses assuming that the filer
        # will optimize for the larger deduction.
        smaller_of_income_percentage_and_expenses = max_(
            percentage_based_amount, expenses
        )
        return where(
            p.expense_based_deduction_applies[state_code],
            smaller_of_income_percentage_and_expenses,
            percentage_based_amount,
        )
