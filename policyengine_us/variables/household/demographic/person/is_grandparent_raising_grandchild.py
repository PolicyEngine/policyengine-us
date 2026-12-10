from policyengine_us.model_api import *


class is_grandparent_raising_grandchild(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Is a grandparent raising a grandchild"
    documentation = (
        "Whether this person is a grandparent raising a grandchild in place of "
        "the child's parents. Programs that read it apply their own enrollment, "
        "age and custody conditions."
    )
