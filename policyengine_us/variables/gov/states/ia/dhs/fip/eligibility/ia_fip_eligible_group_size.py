from policyengine_us.model_api import *


class ia_fip_eligible_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Iowa FIP eligible group size"
    documentation = (
        "Total group members in the SPM unit. When unmarried parents have "
        "independent grants, each standard uses that family's own size. "
        "Two groups of two therefore report four people here."
    )
    unit = "person"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 9, 30-31
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=9"
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2010_07_01(spm_unit, period, parameters):
        return spm_unit.sum(spm_unit.members("ia_fip_group_member", period))
