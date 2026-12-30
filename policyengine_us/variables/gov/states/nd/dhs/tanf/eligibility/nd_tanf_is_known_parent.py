from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class nd_tanf_is_known_parent(Variable):
    value_type = bool
    entity = Person
    label = "Known parent of a child in the North Dakota TANF household"
    documentation = (
        "A caretaker whom parent ids name as the parent of a child who meets the "
        "deprivation requirement. A child on SSI counts only if no other child "
        "does. A minor parent or a pregnant girl who lives with both her parents "
        "doesn't count, because she can have a case of her own."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_25_05.htm",
    )

    def formula(person, period, parameters):
        year = period.this_year
        is_caretaker = person("nd_tanf_is_caretaker", period)
        qualifies = person("is_person_demographic_tanf_eligible", period)
        needy = (
            qualifies
            & ~is_caretaker
            & person("nd_tanf_meets_deprivation_requirement", period)
        )
        # A child on SSI makes a parent eligible only as the last child at home.
        included = needy & ~person("nd_tanf_receives_ssi", period)
        eligible_child = where(person.spm_unit.any(included), included, needy)
        first, second = co_resident_parent_indices(person, year)
        own_case = (
            (person("is_parent", year) | person("is_pregnant", period))
            & (first >= 0)
            & (second >= 0)
        )
        children = linked_child_count(person, year, eligible_child & ~own_case)
        return is_caretaker & (children > 0)
