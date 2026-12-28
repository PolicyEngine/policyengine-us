from policyengine_us.model_api import *


class ny_qualified_geothermal_energy_system_expenditures(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified geothermal energy system equipment expenditures"
    documentation = "Qualified purchase costs or lease payments made in the current year. For a qualifying lease, also enter the total contractual payments."
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(2)
    defined_for = StateCode.NY
