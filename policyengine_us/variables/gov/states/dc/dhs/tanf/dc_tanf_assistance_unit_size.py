from policyengine_us.model_api import *


class dc_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF) assistance unit size"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15"
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        receives_ssi = person("dc_tanf_receives_ssi", period)
        gac_child = person("dc_gac_eligible_child", period)
        # GAC children have already been removed from the count.
        ssi_exclusions = spm_unit.sum(receives_ssi & ~gac_child)
        return (
            spm_unit("spm_unit_size", period)
            - spm_unit("dc_gac_assistance_unit_size", period)
            - ssi_exclusions
        )
