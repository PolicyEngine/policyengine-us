from policyengine_us.model_api import *


class mn_ui_high_quarter_wages(Variable):
    """Wage credits in the highest-wage quarter of the claim's base period.
    PolicyEngine cannot derive quarterly wages from annual data, so this
    is a direct input.
    """

    value_type = float
    entity = Person
    label = "Minnesota UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/2026/cite/268.07#stat.268.07.2a"
