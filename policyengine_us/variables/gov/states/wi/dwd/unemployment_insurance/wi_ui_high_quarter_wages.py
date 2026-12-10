from policyengine_us.model_api import *


class wi_ui_high_quarter_wages(Variable):
    """Covered wages credited to the highest-wage regular base-period quarter.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Wisconsin UI high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WI
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/108/05/1/r"
