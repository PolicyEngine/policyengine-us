from policyengine_us.model_api import *


class ny_geothermal_lease_years_elapsed(Variable):
    value_type = int
    entity = TaxUnit
    label = "Tax years since the first eligible year of the New York geothermal lease"
    documentation = "Enter zero in the first tax year in which the lease credit is allowed, one in the next tax year, and so on."
    unit = "year"
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(2)(D)
    defined_for = StateCode.NY
