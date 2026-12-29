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
    documentation = (
        "Enter the provider locality for the year or every applicable month. "
        "A blank or UNKNOWN uses the family's locality. For a full year in "
        "Fairfax County, a January entry alone leaves eleven months to enter."
    )
    definition_period = MONTH
    defined_for = StateCode.VA
    # PDF page 87
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=87"

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
