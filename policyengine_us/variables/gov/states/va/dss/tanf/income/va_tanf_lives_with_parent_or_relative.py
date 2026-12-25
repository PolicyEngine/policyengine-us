from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class va_tanf_lives_with_parent_or_relative(Variable):
    value_type = bool
    entity = Person
    label = "Lives with a parent or relative for Virginia TANF"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title63.2/chapter6/section63.2-602/",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section10/",
    )
    documentation = (
        "Whether the child lives with a parent or relative. Supply the "
        "relationship when known. Otherwise, a parent whom parent_1_id or "
        "parent_2_id names in the household counts, and another adult in the "
        "SPM unit is a proxy for a parent or relative. The statute's list of "
        "relatives has neither the student's spouse nor the student's child, "
        "nor the other parent whom that child's parent ids name."
    )

    def formula(person, period, parameters):
        first, second = co_resident_parent_indices(person, period)
        lives_with_named_parent = (first >= 0) | (second >= 0)
        adult = person("is_adult", period.this_year)
        # Leave out a spouse only when the spouse is in the same SPM unit.
        unit = person.spm_unit.reference_entity.members_entity_id
        adult_spouse = person.marital_unit.sum(adult) - adult
        spouse_in_unit = person.marital_unit.sum(unit) - unit == unit
        # Leave out an unmarried partner whom the student's child's ids name.
        shared = (first >= 0) & (second >= 0)
        partner = np.full(person.count, -1)
        partner[first[shared]] = second[shared]
        partner[second[shared]] = first[shared]
        marital_unit = person.marital_unit.reference_entity.members_entity_id
        unmarried_partner = (
            (partner >= 0)
            & (unit[partner] == unit)
            & (marital_unit[partner] != marital_unit)
        )
        other_adults = (
            person.spm_unit.sum(adult)
            - adult
            - adult_spouse * spouse_in_unit
            - unmarried_partner * adult[partner]
        )
        return lives_with_named_parent | (other_adults > 0)
