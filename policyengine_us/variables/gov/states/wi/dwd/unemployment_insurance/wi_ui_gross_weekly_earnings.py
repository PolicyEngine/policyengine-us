from policyengine_us.model_api import *


class wi_ui_gross_weekly_earnings(Variable):
    """Gross countable earnings for a representative claimed week.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Wisconsin UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WI
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/108/05/3"
