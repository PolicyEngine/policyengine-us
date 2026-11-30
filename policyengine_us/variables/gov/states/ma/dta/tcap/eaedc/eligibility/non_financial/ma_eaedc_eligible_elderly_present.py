from policyengine_us.model_api import *


class ma_eaedc_eligible_elderly_present(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible elderly present for the Massachusetts EAEDC"
    documentation = (
        "Uses SSI receipt to approximate whether an older applicant is awaiting "
        "an SSI decision or has been found ineligible."
    )
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=58",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/EAEDC.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        person = spm_unit.members
        elderly = person("monthly_age", period) >= p.elderly
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        return spm_unit.any(elderly & is_head_or_spouse & ~receives_ssi)
