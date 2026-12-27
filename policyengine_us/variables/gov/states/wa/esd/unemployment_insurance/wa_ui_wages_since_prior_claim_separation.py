from policyengine_us.model_api import *


class wa_ui_wages_since_prior_claim_separation(Variable):
    """Wages earned from work since the separation for the previous claim.

    Use the last separation before the prior claim if the claimant was
    unemployed when applying, or the first separation in the prior benefit
    year if they applied while employed. PolicyEngine cannot derive wages
    since a separation from annual data, so this is a direct input.
    """

    value_type = float
    entity = Person
    label = "Washington UI wages since the prior claim separation"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=50.04.030"
