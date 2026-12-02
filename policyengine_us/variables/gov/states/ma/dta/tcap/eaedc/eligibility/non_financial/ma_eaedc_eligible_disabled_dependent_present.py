from policyengine_us.model_api import *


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
        return (
            (spm_unit.sum(applicant) == 1)
            & spm_unit.any(recipient)
            & ~spm_unit.any(recipient & ~eligible_recipient)
        )
