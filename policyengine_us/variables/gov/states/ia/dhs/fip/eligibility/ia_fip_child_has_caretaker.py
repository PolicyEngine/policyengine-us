from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    lives_with_caretaker,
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
        parent = role == role.possible_values.PARENT
        applicant = person("ia_fip_separate_applicant", period)
        choice = person("ia_fip_separate_application", period.this_year)
        kin = applicant & (choice == choice.possible_values.CHILD_ONLY)
        return kin | lives_with_caretaker(person, period, parent)
