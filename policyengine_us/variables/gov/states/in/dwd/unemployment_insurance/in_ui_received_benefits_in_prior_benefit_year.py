from policyengine_us.model_api import *


class in_ui_received_benefits_in_prior_benefit_year(Variable):
    """Whether the claimant received benefits in the preceding benefit year.

    PolicyEngine cannot derive this figure from annual data. Supply it as
    a direct input, which defaults to zero.
    """

    value_type = bool
    entity = Person
    label = "Indiana UI received benefits in the prior benefit year"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_14.pdf#page=6",)
