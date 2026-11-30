from policyengine_us.model_api import *


class va_conformity_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Virginia Schedule ADJ conformity additions to federal adjusted gross income"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2025-sch-a-instructions.pdf#page=1"
