from policyengine_us.model_api import *


class wy_ui_wages_since_prior_benefit_year(Variable):
    """Direct input of the wages for services after the start of the preceding benefit year.

    PolicyEngine cannot derive this claim-level figure from annual data, so it
    defaults to zero and must be supplied by the household calculator.
    """

    value_type = float
    entity = Person
    label = "Wyoming UI wages since prior benefit year"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WY
    # PDF pages 40-41
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=40",)
