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
        # Under 7 CFR 273.11(a), income less costs is averaged over the
        # period it covers, modeled here as a year. The annual deduction
        # reads rules on January 1, so a rule starting later in the year
        # applies from the next year. Georgia's condition covers every
        # modeled year.
        has_cost = spm_unit("snap_self_employment_has_allowable_cost", period)
        requires_cost = p.standard_deduction_requires_cost[state_code].astype(bool)
        percentage_allowed = has_cost | ~requires_cost
        percentage_based_amount = (
            income_percentage * self_employment_income * percentage_allowed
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
