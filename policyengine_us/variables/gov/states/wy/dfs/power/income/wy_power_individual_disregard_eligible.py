from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class wy_power_individual_disregard_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Wyoming POWER's individual worker disregard"
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/"
    )
    documentation = (
        "DFS §906.B.1 covers eligible workers including caretaker "
        "relatives. Infer applicant status for adults and parents, and "
        "for the sole member of a unit. Treat minors and 18-year-old "
        "secondary students living with their parents in the unit as "
        "children. Supply eligibility directly when these roles differ."
    )
    defined_for = StateCode.WY

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit.reference_entity.members_entity_id
        with_parent = ((first >= 0) & (unit[first] == unit)) | (
            (second >= 0) & (unit[second] == unit)
        )
        child = (age < 18) | ((age == 18) & person("is_in_secondary_school", year))
        applicant = (
            (age >= 18)
            | person("is_parent", year)
            | (person.spm_unit.nb_persons() == 1)
        )
        return applicant & ~(child & with_parent)
