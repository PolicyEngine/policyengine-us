from policyengine_us.model_api import *


class wv_works_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "West Virginia WV Works income eligible"
    definition_period = MONTH
    reference = (
        "https://code.wvlegislature.gov/9-9-3/",
        "https://bfa.wv.gov/media/40020/download?inline#page=586",
    )
    defined_for = StateCode.WV

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wv.dhhr.works
        gross_income = add(
            spm_unit,
            period,
            ["wv_works_gross_earned_income", "tanf_gross_unearned_income"],
        )
        size = spm_unit("wv_works_assistance_group_size", period)
        capped_size = np.clip(size, 1, p.max_household_size)
        income_limit = p.income.standard_of_need.amount[capped_size]
        return (size > 0) & (gross_income <= income_limit)
