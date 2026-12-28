from policyengine_us.model_api import *


class is_experiencing_domestic_violence(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Is experiencing domestic violence"
    documentation = (
        "Whether this person is experiencing domestic violence. Programs that "
        "read it apply their own verification and time limits."
    )
