from policyengine_us.model_api import *


class ny_geothermal_lease_credit_prior_years(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York geothermal lease credit claimed in prior years"
    documentation = "Enter the total credit calculated on this lease in prior years, including amounts refunded or carried forward."
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(2)(D)
    defined_for = StateCode.NY
