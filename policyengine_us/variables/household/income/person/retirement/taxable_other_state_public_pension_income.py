from policyengine_us.model_api import *


class taxable_other_state_public_pension_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = YEAR
    reference = "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=9"
    label = "Taxable public pension income from another state"
    documentation = (
        "Part of taxable_public_pension_income paid by a state or local "
        "government plan in another state. Include it in the public pension total."
    )
    default_value = 0
    uprating = "calibration.gov.irs.soi.taxable_pension_income_per_capita"
