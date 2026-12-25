from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class va_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets Virginia TANF dependent-child age and living arrangement rules"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Use linked parents across SPM units in the same household. Otherwise "
        "related adults in the same SPM unit approximate caretaker relatives. "
        "Supply va_tanf_authorized_placement for other known arrangements. "
        "Supply monthly_age or dependent-child overrides for every person "
        "in the simulation for the month."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title63.2/chapter6/section63.2-602/"
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("monthly_age", period)
        p = parameters(period).gov.states.va.dss.tanf.eligibility.age_limit
        full_time_secondary = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        age_eligible = age < where(full_time_secondary, p.student, p.non_student)

        potential_caretaker = (
            (age >= p.non_student)
            | person("is_mother", year)
            | person("is_father", year)
        )
        first, second = co_resident_parent_indices(person, year)
        with_parent = (first >= 0) | (second >= 0)
        related = person("is_related_to_head_or_spouse", year)
        relative = related & potential_caretaker
        with_relative = related & (person.spm_unit.sum(relative) > relative)
        placement = person("va_tanf_authorized_placement", period)
        return age_eligible & (with_parent | with_relative | placement)
