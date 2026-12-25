from policyengine_us.model_api import *


class wy_ui_gross_weekly_earnings(Variable):
    """Direct input of the earnings payable for a claimed week.

    PolicyEngine cannot derive this claim-level figure from annual data, so it
    defaults to zero and must be supplied by the household calculator.
    """

    value_type = float
    entity = Person
    label = "Wyoming UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WY
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=37",)
