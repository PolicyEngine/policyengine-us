from policyengine_us.model_api import *


class ny_geothermal_energy_system_refund_elected(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Elects a refund of unused New York geothermal credit"
    documentation = "Eligible filers are assumed to elect a refund. Set to false if the filer chooses to carry the credit forward."
    default_value = True
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(9)
    defined_for = StateCode.NY
