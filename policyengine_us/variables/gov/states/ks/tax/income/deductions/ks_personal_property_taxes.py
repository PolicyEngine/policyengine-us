from policyengine_us.model_api import *


class ks_personal_property_taxes(Variable):
    value_type = float
    entity = Person
    label = "Personal property taxes paid for Kansas itemized deductions"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = "State and local personal property taxes paid during the year that are based on value alone and imposed yearly, such as the value-based part of a vehicle registration fee, for Kansas Schedule A line 6."
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0120.html",
        "https://www.ksrevenue.gov/pdf/ip26.pdf#page=14",
    )
    defined_for = StateCode.KS
