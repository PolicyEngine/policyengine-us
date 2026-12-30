from policyengine_us.model_api import *


class ny_geothermal_energy_system_credit_carryover(Variable):
    value_type = float
    entity = TaxUnit
    label = "Unused New York geothermal credit carried into the tax year"
    documentation = "Enter the unexpired credit from the prior five tax years available for use this year. Exclude amounts already refunded or used against tax."
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(9)
    defined_for = StateCode.NY
