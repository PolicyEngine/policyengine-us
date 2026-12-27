from policyengine_us.model_api import *


class tx_ui_has_prior_benefit_year(Variable):
    """Whether the claimant established a prior unemployment benefit year.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = bool
    entity = Person
    label = "Texas UI claimant has a prior benefit year"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.TX
    reference = ("https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.021",)
