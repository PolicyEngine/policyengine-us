from policyengine_us.model_api import *


class il_tanf_countable_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable gross earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.dhs.state.il.us/page.aspx?item=15870"
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        gross_earned_income = person("il_tanf_gross_earned_income", period)
        # Use each person's monthly earnings as one paycheck when only monthly
        # totals are available.
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        whole_dollar_budget = enrolled | (period.start >= (2026, 10, 1))
        budgeted_earnings = where(
            whole_dollar_budget, np.trunc(gross_earned_income), gross_earned_income
        )
        return spm_unit.sum(is_head_or_spouse * budgeted_earnings)
