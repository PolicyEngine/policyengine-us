from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.income.earned.il_tanf_countable_earned_income_for_grant_calculation import (
    il_tanf_grant_earnings_budget,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.income.unearned.il_tanf_countable_unearned_income import (
    il_tanf_drop_cents,
)


class il_tanf_countable_income_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable income for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15884",  # PM 10-04-02
        "https://www.dhs.state.il.us/page.aspx?item=15885",  # WAG 10-04-02
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.155",
        "https://www.dhs.state.il.us/page.aspx?item=15864",
        "https://www.dhs.state.il.us/page.aspx?item=15865",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        earned = spm_unit(
            "il_tanf_countable_earned_income_for_grant_calculation", period
        )
        unearned = spm_unit("il_tanf_countable_unearned_income", period)
        _, unused_share, excluded_parent = il_tanf_grant_earnings_budget(
            spm_unit, period, parameters
        )
        # PM 10-04-02 covers all income. Only the excluded parents' own
        # unearned income can use the share left after diverting earnings.
        person = spm_unit.members
        excluded_unearned = spm_unit.sum(
            excluded_parent * person("il_tanf_gross_unearned_income", period)
        )
        everybody = il_tanf_drop_cents(unearned)
        others = il_tanf_drop_cents(max_(unearned - excluded_unearned, 0))
        diverted = min_(unused_share, max_(everybody - others, 0))
        return earned + everybody - diverted
