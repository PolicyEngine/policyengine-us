from policyengine_us.model_api import *


class wy_ui_statewide_average_annual_wage(Variable):
    """Direct input of the statewide average annual wage applicable to the claim.

    PolicyEngine cannot derive this claim-level figure from annual data, so it
    defaults to zero and must be supplied by the household calculator.
    """

    value_type = float
    entity = Person
    label = "Wyoming statewide average annual wage for UI"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WY
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=37",)
