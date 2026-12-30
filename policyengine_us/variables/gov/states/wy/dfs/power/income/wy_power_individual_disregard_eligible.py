from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.power.income.wy_power_student_earnings_exempt import (
    secondary_pupil,
)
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
        "for the sole member of a unit. If the adults receive SSI, infer "
        "it for the children who are left. Treat minors and 18-year-old "
        "secondary students living with their parents in the unit as "
        "children unless their own child lives with them. Supply eligibility "
        "directly when these roles differ."
    )
    defined_for = StateCode.WY

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit.reference_entity.members_entity_id
        # Section 507 leaves a parent on SSI out of the unit.
        member = person("wy_power_unit_member", period)
        with_parent = ((first >= 0) & (unit[first] == unit) & member[first]) | (
            (second >= 0) & (unit[second] == unit) & member[second]
        )
        child = (age < 18) | ((age == 18) & secondary_pupil(person, period))
        adult = (age >= 18) | person("is_parent", year)
        only_children_left = person.spm_unit.any(~member) & ~person.spm_unit.any(
            member & adult
        )
        applicant = adult | (person.spm_unit.nb_persons() == 1) | only_children_left
        # A parent flag alone does not establish that a child lives here.
        has_child = person("own_children_in_household", year) > 0
        has_child[first[first >= 0]] = True
        has_child[second[second >= 0]] = True
        return (applicant & ~(child & with_parent)) | (child & has_child)
