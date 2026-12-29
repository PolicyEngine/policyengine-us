from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


class va_ccsp_provider_county(Variable):
    value_type = Enum
    possible_values = County
    default_value = County.UNKNOWN
    entity = Person
    label = "County or independent city of the Virginia CCSP provider"
    definition_period = MONTH
    defined_for = StateCode.VA
    # PDF page 87
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=87"
