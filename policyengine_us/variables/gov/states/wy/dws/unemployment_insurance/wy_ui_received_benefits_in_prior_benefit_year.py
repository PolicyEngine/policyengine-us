from policyengine_us.model_api import *


class wy_ui_received_benefits_in_prior_benefit_year(Variable):
    """Whether the claimant received benefits in the preceding benefit year.

    PolicyEngine cannot derive this claim-history fact from annual data, so it
    defaults to false and must be supplied by the household calculator.
    """

    value_type = bool
    entity = Person
    label = "Received Wyoming UI in the prior benefit year"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.WY
    # PDF pages 40-41
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=40",)
