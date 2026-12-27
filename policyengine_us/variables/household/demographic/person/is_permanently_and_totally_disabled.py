from policyengine_us.model_api import *


class is_permanently_and_totally_disabled(Variable):
    value_type = bool
    entity = Person
    label = "Is permanently and totally disabled"
    documentation = (
        "Whether the person has a permanent and total disability. If you "
        "enter this for anybody, enter it for every person with a "
        "disability: a person without an entry then counts as not "
        "permanently and totally disabled. An entry carries into later years "
        "unless they have their own. When nobody in the simulation has an entry "
        "for the year or an earlier one, Ohio HEAP uses is_disabled instead."
    )
    definition_period = YEAR
