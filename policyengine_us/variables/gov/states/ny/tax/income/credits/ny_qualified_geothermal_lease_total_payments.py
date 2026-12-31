from policyengine_us.model_api import *


class ny_qualified_geothermal_lease_total_payments(Variable):
    value_type = float
    entity = TaxUnit
    label = "Total qualified payments under a New York geothermal lease"
    documentation = "Enter total payments under the qualifying written lease of at least ten years. A positive amount identifies a lease claim."
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(2)
    defined_for = StateCode.NY
