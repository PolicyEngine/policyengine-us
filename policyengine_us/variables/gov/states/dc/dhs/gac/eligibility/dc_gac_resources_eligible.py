from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.eligibility.dc_tanf_resources_eligible import (
    meets_dc_resource_limit,
)


class dc_gac_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC General Assistance for Children (GAC) due to resources"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(c)(1)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        # GAC uses TANF's test for its own unit, which leaves the caretaker out.
        members = spm_unit.members("dc_gac_eligible_child", period)
        resources = spm_unit("dc_gac_countable_resources", period)
        return meets_dc_resource_limit(spm_unit, period, parameters, members, resources)
