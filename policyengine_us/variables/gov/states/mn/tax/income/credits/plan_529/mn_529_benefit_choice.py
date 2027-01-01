from policyengine_us.model_api import *


class Minnesota529Benefit(Enum):
    NOT_STATED = "Not stated"
    CREDIT = "Credit"
    SUBTRACTION = "Subtraction"


class mn_529_benefit_choice(Variable):
    value_type = Enum
    possible_values = Minnesota529Benefit
    default_value = Minnesota529Benefit.NOT_STATED
    entity = TaxUnit
    label = "Minnesota 529 contribution benefit choice"
    definition_period = YEAR
    reference = "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1529-26.pdf#page=1"
    defined_for = StateCode.MN
