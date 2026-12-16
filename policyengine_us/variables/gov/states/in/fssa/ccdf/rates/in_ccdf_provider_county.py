from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


class in_ccdf_provider_county(Variable):
    value_type = Enum
    entity = Person
    possible_values = County
    default_value = County.UNKNOWN
    definition_period = MONTH
    defined_for = StateCode.IN
    label = "Indiana CCDF provider county"
    documentation = "If unspecified, regional rates use the child's household county."
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=13"
    )
