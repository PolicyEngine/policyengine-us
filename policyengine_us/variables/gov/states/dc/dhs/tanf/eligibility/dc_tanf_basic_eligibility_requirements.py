from policyengine_us.model_api import *


class dc_tanf_basic_eligibility_requirements(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Basic eligibility requirements for DC Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = "https://dhs.dc.gov/service/tanf-district-families"
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        demographic_eligible = (
            add(spm_unit, period, ["dc_tanf_demographic_eligible_person"]) > 0
        )
        # The unit needs the caretaker or a relative. If all of them get SSI,
        # nobody is left in it.
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        related = person("is_related_to_head_or_spouse", period)
        has_member = spm_unit.any(member & related)
        income_eligible = spm_unit("dc_tanf_income_eligible", period)
        resources_eligible = spm_unit("dc_tanf_resources_eligible", period)
        return demographic_eligible & has_member & income_eligible & resources_eligible
