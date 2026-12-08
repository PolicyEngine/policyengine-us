from policyengine_us.model_api import *


class ny_geothermal_energy_system_service_date(Variable):
    value_type = date
    entity = TaxUnit
    label = "Date New York geothermal energy equipment was placed in service"
    documentation = "The cap calculation uses January 1 of the tax year when this input is omitted. For an ongoing lease, enter the original service date in each claim year."
    default_value = date.min
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(1)
    defined_for = StateCode.NY
