from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    lives_with_another,
    names_parent,
    without_adult_in_family,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class ia_fip_child_has_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Child lives with their own Iowa FIP parent or specified relative"
    definition_period = MONTH
    defined_for = "ia_fip_is_child"
    documentation = (
        "A child whose parent ids name only parents outside the home is left "
        "out when a FIP parent of another child lives there, because the "
        "inputs can't tell a stepchild from a grandchild. For a grandchild or "
        "another relative, report the caretaker as INCLUDED_RELATIVE in "
        "ia_fip_reported_caretaker_role."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1",
        # PDF pages 58, 107-109
        "https://hhs.iowa.gov/media/3968/download#page=58",
        "https://hhs.iowa.gov/media/3970/download#page=107",
    )

    def formula(person, period, parameters):
        role = person("ia_fip_caretaker_role", period)
        r = role.possible_values
        parent = role == r.PARENT
        reported = person("ia_fip_reported_caretaker_role", period)

        def another_in_unit(selected):
            # Minors who are parents or relatives aren't their own caretaker.
            return person.spm_unit.sum(selected) > selected

        has_ids = has_parent_ids(person, period.this_year)
        presumed_parent = ~has_ids & (
            lives_with_another(person, parent)
            | (
                without_adult_in_family(person, period.this_year)
                & another_in_unit(parent)
            )
            | another_in_unit(reported == r.PARENT)
        )
        # The inputs don't say which child a specified relative cares for.
        relative = another_in_unit(
            (role == r.INCLUDED_RELATIVE) | (role == r.EXCLUDED_RELATIVE)
        )
        # Beside a FIP parent, a child whose ids don't name that parent is the
        # stepparent's own or someone else's, and stays out of the application.
        parent_in_unit = person.spm_unit.any(parent)
        stepparent = another_in_unit(reported == r.STEPPARENT) & ~(
            has_ids & parent_in_unit
        )
        # With only absent parents named and no FIP parent in the unit, the child
        # lives with the tax unit head, who is a relative outside the grant.
        year = period.this_year
        head = person("is_tax_unit_head_or_spouse", year) & (reported == r.NOT_REPORTED)
        kin = (
            has_ids
            & ~parent_in_unit
            & ~names_parent(person, period, np.ones(person.count, dtype=bool))
            & person("is_related_to_head_or_spouse", year)
            & lives_with_another(person, head)
        )
        return (
            names_parent(person, period, parent)
            | presumed_parent
            | relative
            | stepparent
            | kin
        )
