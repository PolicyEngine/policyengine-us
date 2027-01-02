from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


def qualifying_people(person, period, parameters):
    name = "is_person_demographic_tanf_eligible"
    eligible = person(name, period)
    entered = reported(person, name, period)
    if not np.any(entered):
        return eligible
    # A person entry suppresses the federal formula across all homes.
    # Restore its yearly age and pregnancy tests only in units with no entry.
    limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", period)
    limit = where(student, limits.student, limits.non_student)
    default = (person("age", period.this_year) < limit) | person("is_pregnant", period)
    return where(person.spm_unit.any(entered), eligible, default)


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
        qualifying_person = qualifying_people(spm_unit.members, period, parameters)
        demographic_eligible = where(
            reported(spm_unit, "is_demographic_tanf_eligible", period),
            demographic_eligible,
            spm_unit.any(qualifying_person),
        )
        # Per Section 503: the parent of a child on SSI stays eligible, though
        # Section 507 leaves the child out of the unit
        parent = spm_unit.members("wy_power_parent_of_ssi_child", period)
        # The parent test infers SSI from nonmembership. An emancipated
        # minor excluded under Ch. 1 §9(a)(iii) cannot establish that claim.
        emancipated = spm_unit.members("wy_power_emancipated", period) & (
            spm_unit.members("age_in_month", period) < 18
        )
        if np.any(emancipated):
            ssi = spm_unit.members("ssi", period) > 0
            parent = parent & spm_unit.project(
                ~spm_unit.any(emancipated) | spm_unit.any(ssi & ~emancipated)
            )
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
