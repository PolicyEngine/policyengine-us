from policyengine_us.model_api import *


class il_tanf_countable_income_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable income for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15864",
        "https://www.dhs.state.il.us/page.aspx?item=15865",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        earned = spm_unit(
            "il_tanf_countable_earned_income_for_grant_calculation", period
        )
        unearned = spm_unit("il_tanf_countable_unearned_income", period)
        # WAG 10-02-02-c drops cents from income. Round to cents first, so float
        # error cannot turn $300 into $299.
        return earned + np.trunc(np.round(unearned, 2))
