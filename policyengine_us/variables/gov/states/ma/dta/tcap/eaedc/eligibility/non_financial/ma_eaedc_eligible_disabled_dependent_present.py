from policyengine_us.model_api import *


class ma_eaedc_eligible_disabled_dependent_present(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Disabled dependent present for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        # PDF pages 7, 18, 21, 26 and 28.
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=26",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Categorical_Req/Care_DisabledOvw.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.income
        person = spm_unit.members
        is_disabled = person("is_disabled", period)
        is_dependent = person("is_tax_unit_dependent", period)
        earned_income = person("ma_tcap_gross_earned_income", period)
        return spm_unit.any(
            is_disabled & is_dependent & (earned_income < p.disabled_limit)
        )

    # The EAEDC earned-income disregard parameters begin in 2022.
    def formula_2022(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.income
        person = spm_unit.members
        is_disabled = person("is_disabled", period)
        is_dependent = person("is_tax_unit_dependent", period)
        earned_income = person("ma_eaedc_earned_income_after_disregard_person", period)
        unearned_income = person("ma_tcap_gross_unearned_income", period)
        countable_income = earned_income + unearned_income
        return spm_unit.any(
            is_disabled & is_dependent & (countable_income <= p.disabled_limit)
        )
