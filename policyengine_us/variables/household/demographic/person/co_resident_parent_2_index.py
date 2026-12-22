from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    _parent_indices,
)


class co_resident_parent_2_index(Variable):
    value_type = int
    entity = Person
    label = "Row of the co-resident parent that parent_2_id names"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "The position, in this simulation's list of people, of the household "
        "member parent_2_id names, or -1 when it names none or repeats the "
        "first parent. Formulas share this lookup so each simulation resolves "
        "the ids once. Positions change with the people in the simulation: "
        "supply parent_2_id, not this variable."
    )

    def formula(person, period, parameters):
        return _parent_indices(person, period, person.household)[1]
