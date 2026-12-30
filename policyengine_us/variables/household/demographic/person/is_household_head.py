from policyengine_us.model_api import *


class is_household_head(Variable):
    value_type = bool
    entity = Person
    label = "is head of this household"
    documentation = (
        "When nobody in the family is entered as the head, Washington cash "
        "assistance takes the oldest member for a caretaker. If a parent cares "
        "for the child and a dependent grandmother is the oldest, enter the "
        "parent as the head. To leave out the income of a grandmother on SSI, "
        "enter both parent ids of the child as well."
    )
    definition_period = ETERNITY
