from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    entered_county_str,
)


class childcare_provider_county(Variable):
    value_type = Enum
    possible_values = County
    default_value = County.UNKNOWN
    entity = Person
    label = "County of the child's care provider"
    documentation = (
        "Enter the county where the child's care is given if it isn't the "
        "family's own. A blank, UNKNOWN or a county in another state uses the "
        "family's county. An entry counts for its own year. Only the state "
        "programs whose notes name this entry read it. The others use the "
        "family's county."
    )
    definition_period = YEAR

    # Core carries an entry without a formula into later years, but only until
    # another household enters one. Every year without an entry starts blank.
    def formula(person, period, parameters):
        return County.encode(np.full(person.count, "UNKNOWN"))


def childcare_county_str(person, period):
    """The provider's county for each child or, without one, the family's."""
    year = period.this_year
    provider = person("childcare_provider_county", year).decode_to_str().astype(str)
    state = person.household("state_code", year).decode_to_str().astype(str)
    in_state = np.char.endswith(provider, np.char.add("_", state))
    return np.where(in_state, provider, entered_county_str(person.household, period))
