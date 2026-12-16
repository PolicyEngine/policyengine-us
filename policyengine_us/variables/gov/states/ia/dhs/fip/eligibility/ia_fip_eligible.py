from policyengine_us.model_api import *


class ia_fip_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Iowa FIP eligible"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 1, 9, 30
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=1",
        "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        # Must have at least one eligible child (uses federal demographic rules)
        has_children = spm_unit("is_demographic_tanf_eligible", period)
        # Must meet immigration status eligibility (citizen or qualified alien)
        # Per Iowa legal code 441—41.23(239B), 41.23(5)
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        resources_eligible = spm_unit("ia_fip_resources_eligible", period)
        income_eligible = spm_unit("ia_fip_income_eligible", period)

        return (
            has_children & immigration_eligible & resources_eligible & income_eligible
        )

    def formula_2010_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        child = person("ia_fip_is_child", period)
        immigration_eligible = person(
            "ia_fip_immigration_status_eligible_person", period
        )
        # A child receiving SSI can still meet the family's child requirement.
        has_child = spm_unit.any(child & immigration_eligible)
        role = person("ia_fip_caretaker_role", period)
        has_caretaker = spm_unit.any(role != role.possible_values.NONE)
        has_eligible_group = spm_unit("ia_fip_eligible_group_size", period) > 0
        resources_eligible = spm_unit("ia_fip_resources_eligible", period)
        income_eligible = spm_unit("ia_fip_income_eligible", period)
        return (
            has_child
            & has_caretaker
            & has_eligible_group
            & resources_eligible
            & income_eligible
        )
