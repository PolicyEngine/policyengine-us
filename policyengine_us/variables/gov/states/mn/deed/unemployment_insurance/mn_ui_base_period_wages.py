from policyengine_us.model_api import *


class mn_ui_base_period_wages(Variable):
    """Wages paid in covered employment during the claim's base period.
    PolicyEngine cannot derive these wage credits from annual data, so this
    is a direct input. Supply the wages for the applicable four quarters.
    """

    value_type = float
    entity = Person
    label = "Minnesota UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/2026/cite/268.035#stat.268.035.27"
