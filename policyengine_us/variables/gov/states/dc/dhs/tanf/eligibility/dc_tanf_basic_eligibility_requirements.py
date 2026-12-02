from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.eligibility.dc_tanf_resources_eligible import (
    meets_dc_tanf_resource_limit,
)


class dc_tanf_basic_eligibility_requirements(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Basic eligibility requirements for DC Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = (
        "https://dhs.dc.gov/service/temporary-cash-assistance-needy-families-tanf",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        demographic_eligible = (
            add(spm_unit, period, ["dc_tanf_demographic_eligible_person"]) > 0
        )
        income_eligible = spm_unit("dc_tanf_income_eligible", period)
        resources_eligible = spm_unit("dc_tanf_resources_eligible", period)
        # The TANF payment unit excludes children who qualify only for GAC.
        gac_only_child = spm_unit.members("dc_gac_eligible_child", period)
        resources_eligible = resources_eligible & (
            ~spm_unit.any(gac_only_child)
            | meets_dc_tanf_resource_limit(
                spm_unit, period, parameters, ~gac_only_child
            )
        )
        return demographic_eligible & income_eligible & resources_eligible
