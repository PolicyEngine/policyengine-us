from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ca_tanf_mixed_status_aided_members(Variable):
    value_type = int
    entity = SPMUnit
    label = "CalWORKs aided members in a mixed-status family"
    documentation = (
        "Zero means nobody can form an assistance unit. A value of -1 keeps "
        "the existing grant calculation when everyone meets the immigration "
        "requirements or the family's circumstances are unclear."
    )
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=15",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=25",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=53",
        "https://www.ecfr.gov/current/title-45/section-260.30",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ca_tanf_is_assistance_unit_member", period)
        status = person("ca_tanf_immigration_status_eligible_person", period)
        excluded = member & ~status
        if not excluded.any():
            return spm_unit.filled_array(-1, dtype=int)

        pregnant = person("is_pregnant", period)
        child, parent, _, _ = parent_roles(person, period, parameters)
        # From 18 on only a full-time pupil is a child (45 CFR 260.30).
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        part_time = reported(person, "is_full_time_student", period) & ~person(
            "is_full_time_student", period
        )
        too_old = child & (person("age", period) >= limit) & part_time
        child = child & ~too_old
        aided = member & status & ~(too_old & ~parent & ~pregnant)
        expecting = aided & pregnant
        # An SSI/SSP child can qualify a caretaker (MPP 82-820.21 and .23).
        # Otherwise, without an eligible child, only a pregnant person can
        # form a unit of one (MPP 82-836.1).
        through_child = spm_unit.any(child & (aided | ~member))
        pregnant_count = spm_unit.sum(expecting)
        count = where(through_child, spm_unit.sum(aided), pregnant_count)

        # For a pregnancy alone, include an excluded spouse in family needs
        # only when the relationship is known independently of ages.
        spouse = person("ssi_co_resident_spouse_index", period)
        entered = ~person.marital_unit("is_couple_inferred_from_ages", period)
        excluded_spouse = (
            excluded & entered & (spouse >= 0) & expecting[np.maximum(spouse, 0)]
        )
        other_adult = where(
            spm_unit.any(child),
            spm_unit("ca_tanf_has_other_adult", period),
            spm_unit.any(member & ~expecting & ~excluded_spouse),
        )
        not_alone = ~through_child & (
            (pregnant_count > 1) | spm_unit.any(aided & ~pregnant)
        )
        keep = (count > 0) & (other_adult | not_alone)

        # The state list can omit qualified statuses (MPP 42-431.23 and .3).
        # Do not end a grant solely on that basis.
        qualified = np.isin(
            person("immigration_status", period).decode_to_str(),
            parameters(period).gov.dhs.immigration.qualified_noncitizen_status,
        )
        unsure = spm_unit.any(excluded & qualified & (child | pregnant))
        keep = keep | ((count == 0) & unsure)
        return where(spm_unit.any(excluded) & ~keep, count, -1)
