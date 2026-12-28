from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.eligibility.non_financial.ma_eaedc_individual_applicant import (
    eaedc_input_entered,
)


class ma_eaedc_eligible_disabled_dependent_present(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible care recipient present for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=59",
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=26",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Categorical_Req/Care_DisabledOvw.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.income
        person = spm_unit.members
        applicant = person("ma_eaedc_caregiver_applicant", period)
        recipient = person("ma_eaedc_care_recipient", period)
        is_disabled = person("is_disabled", period)
        income = person("ma_eaedc_caregiver_case_countable_income", period)
        assets_eligible = person("ma_eaedc_care_recipient_assets_eligible", period)
        eligible_recipient = (
            is_disabled & ~applicant & (income <= p.disabled_limit) & assets_eligible
        )
        entered = eaedc_input_entered(
            person, period, "ma_eaedc_caregiver_applicant"
        ) | eaedc_input_entered(person, period, "ma_eaedc_care_recipient")
        dependent = person("is_tax_unit_dependent", period)
        earnings = person("ma_tcap_gross_earned_income", period)
        legacy = spm_unit.any(is_disabled & dependent & (earnings < p.disabled_limit))
        verified = (
            (spm_unit.sum(applicant) == 1)
            & spm_unit.any(recipient)
            & ~spm_unit.any(recipient & ~eligible_recipient)
        )
        return where(spm_unit.any(entered), verified, legacy)
