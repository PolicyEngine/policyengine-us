from policyengine_us.model_api import *


class nm_schedule_a_salt(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal Schedule A line 5e SALT for New Mexico"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://realfile.tax.newmexico.gov/2019pit-1-ins.pdf#page=22",
        "https://www.irs.gov/pub/irs-prior/f1040sa--2025.pdf#page=1",
    )
    defined_for = StateCode.NM

    def formula_2019(tax_unit, period):
        return max_(0, min_(tax_unit("salt", period), tax_unit("salt_cap", period)))
