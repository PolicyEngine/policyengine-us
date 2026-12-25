from policyengine_us.model_api import *


class nh_ccap_reported_annual_income_cents(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    default_value = np.iinfo(np.int32).min
    label = (
        "Reported New Hampshire Child Care Scholarship annual countable income in cents"
    )
    documentation = (
        "Optional family total after exclusions under He-C 6910.06(b)-(d). "
        "Integer cents distinguish amounts that share a single float32 wage. "
        "A direct monthly countable income input takes precedence."
    )
    reference = "https://gc.nh.gov/rules/state_agencies/he-c6900.html"
