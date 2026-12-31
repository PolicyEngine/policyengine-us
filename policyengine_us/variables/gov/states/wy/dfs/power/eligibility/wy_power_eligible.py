from policyengine_us.model_api import *


class wy_power_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER eligible"
    definition_period = MONTH
    reference = "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/"
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        # Use federal demographic eligibility (minor child or pregnant)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        member = spm_unit.members("wy_power_unit_member", period)
        qualifying_person = spm_unit.members(
            "is_person_demographic_tanf_eligible", period
        )
        # Per Section 503: the parent of a child on SSI stays eligible, though
        # Section 507 leaves the child out of the unit
        parent = spm_unit.members("wy_power_parent_of_ssi_child", period)
        demographic_eligible = where(
            spm_unit.any(~member),
            spm_unit.any(member & (qualifying_person | parent)),
            demographic_eligible,
        )
        # Per Section 606: Must meet citizenship/alien status requirements
        legal_status = spm_unit.members(
            "is_citizen_or_legal_immigrant", period.this_year
        )
        immigration_eligible = spm_unit.any(member & legal_status)
        income_eligible = spm_unit("wy_power_income_eligible", period)
        resources_eligible = spm_unit("wy_power_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
