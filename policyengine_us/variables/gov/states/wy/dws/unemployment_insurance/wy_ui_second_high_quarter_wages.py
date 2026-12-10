from policyengine_us.model_api import *


class wy_ui_second_high_quarter_wages(Variable):
    """Direct input of the wages in the second-highest quarter of the base period.

    PolicyEngine cannot derive this claim-level figure from annual data, so it
    defaults to zero and must be supplied by the household calculator.
    """

    value_type = float
    entity = Person
    label = "Wyoming UI second-high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WY
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=40",)
