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
        member = person("dc_tanf_is_assistance_unit_member", period)
        gac_child = person("dc_gac_eligible_child", period)
        # The GAC unit's size already takes off a GAC child, one on SSI
        # included, so take off only the other people who aren't members.
        others = spm_unit.sum(~member & ~gac_child)
        return (
            spm_unit("spm_unit_size", period.this_year)
            - spm_unit("dc_gac_assistance_unit_size", period)
            - others
        )
