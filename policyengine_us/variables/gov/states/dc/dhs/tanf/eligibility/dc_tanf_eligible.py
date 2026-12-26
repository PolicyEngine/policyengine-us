from policyengine_us.model_api import *


class dc_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = (
        "https://dhs.dc.gov/service/tanf-district-families",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19b",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        # The work agreement follows a positive eligibility determination.
        return spm_unit("dc_tanf_basic_eligibility_requirements", period)
