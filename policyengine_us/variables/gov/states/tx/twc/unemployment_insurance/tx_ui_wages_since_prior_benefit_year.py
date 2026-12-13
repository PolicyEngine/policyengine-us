from policyengine_us.model_api import *


class tx_ui_wages_since_prior_benefit_year(Variable):
    """Wages earned after the start of the most recent prior benefit year.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Texas UI wages since the start of the prior benefit year"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TX
    reference = ("https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.021",)
