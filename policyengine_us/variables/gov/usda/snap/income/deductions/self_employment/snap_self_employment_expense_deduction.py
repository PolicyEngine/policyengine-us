from policyengine_us.model_api import *


class snap_self_employment_expense_deduction(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    set_input = set_input_divide_by_period
    documentation = (
        "Self-employment income deduction for calculating SNAP benefit amount"
    )
    label = "SNAP self-employment expense deduction"
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(9)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)",
        "https://pamms.dhs.ga.gov/dfcs/snap/3425/",
    )

    def formula(spm_unit, period, parameters):
        self_employment_income = add(
            spm_unit, period, ["snap_gross_self_employment_income_person"]
        )
        # 7 CFR 273.11(a)(2)(i) takes a period's business costs off the same
        # period's income, so the year's costs fall in the months that carry
        # its income, in proportion to that income, or evenly when the year
        # has none.
        annual_income = add(
            spm_unit, period.this_year, ["snap_gross_self_employment_income_person"]
        )
        has_income = annual_income > 0
        income_share = where(
            has_income,
            self_employment_income / where(has_income, annual_income, 1),
            1 / MONTHS_IN_YEAR,
        )
        expenses = (
            spm_unit("snap_self_employment_income_expense", period.this_year)
            * income_share
        )
        p = parameters(period).gov.usda.snap.income.deductions.self_employment
        state_code = spm_unit.household("state_code", period.this_year)
        income_percentage = max_(p.rate[state_code], 0)
        # Some states allow the percentage deduction only to households that
        # establish at least one allowable cost of doing business. The
        # condition can start mid-year (Georgia's in October 2021), so the
        # deduction is figured each month.
        has_cost = spm_unit("snap_self_employment_has_allowable_cost", period.this_year)
        requires_cost = p.standard_deduction_requires_cost[state_code].astype(bool)
        percentage_allowed = has_cost | ~requires_cost
        percentage_based_amount = (
            income_percentage * self_employment_income * percentage_allowed
        )
        # Take the larger of the income percentage and expenses, assuming the
        # household chooses the larger deduction.
        larger_of_income_percentage_and_expenses = max_(
            percentage_based_amount, expenses
        )
        return where(
            p.expense_based_deduction_applies[state_code],
            larger_of_income_percentage_and_expenses,
            percentage_based_amount,
        )
