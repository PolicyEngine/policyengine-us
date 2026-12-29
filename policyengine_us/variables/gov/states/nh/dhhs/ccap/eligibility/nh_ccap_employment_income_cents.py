from policyengine_us.model_api import *


class nh_ccap_employment_income_cents(Variable):
    value_type = int
    entity = Person
    default_value = -1
    definition_period = YEAR
    defined_for = StateCode.NH
    label = "Exact annual employment income in cents for New Hampshire child care scholarships"
    documentation = (
        "Optional original cents when adjacent cents have the same stored "
        "employment income. Leave at -1 if unknown. This cannot supply wages."
    )
    reference = "https://gc.nh.gov/rules/state_agencies/he-c6900.html"
