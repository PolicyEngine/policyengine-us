from policyengine_us.model_api import *


class is_permanently_and_totally_disabled(Variable):
    value_type = bool
    entity = Person
    label = "Is permanently and totally disabled"
    documentation = (
        "Whether the person has a permanent and total disability. Enter it "
        "for every person who has one: a person without an entry counts as "
        "not permanently and totally disabled. Entries carry into later "
        "years until anybody in the simulation has one for a newer year. "
        "From then on, only the newer year's entries count. The model of "
        "Ohio HEAP counts a person as disabled if either this or is_disabled "
        "is true."
    )
    definition_period = YEAR
