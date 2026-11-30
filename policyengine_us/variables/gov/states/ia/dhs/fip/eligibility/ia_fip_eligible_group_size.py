from policyengine_us.model_api import *


class ia_fip_eligible_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Iowa FIP eligible group size"
    unit = "person"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 9, 30-31
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=9"
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2025_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        immigration_eligible = person(
            "ia_fip_immigration_status_eligible_person", period
        )
        receives_ssi = person("ssi", period) > 0
        return spm_unit.sum(immigration_eligible & ~receives_ssi)
