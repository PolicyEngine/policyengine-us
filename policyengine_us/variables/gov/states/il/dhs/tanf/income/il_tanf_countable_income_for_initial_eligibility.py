from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.income.unearned.il_tanf_countable_unearned_income import (
    il_tanf_drop_cents,
)


class il_tanf_countable_income_for_initial_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable income at application"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.155",
        "https://www.dhs.state.il.us/page.aspx?item=15864",
        "https://www.dhs.state.il.us/page.aspx?item=15865",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        earned = spm_unit(
            "il_tanf_countable_earned_income_for_initial_eligibility", period
        )
        unearned = spm_unit("il_tanf_countable_unearned_income", period)
        return earned + il_tanf_drop_cents(unearned)
