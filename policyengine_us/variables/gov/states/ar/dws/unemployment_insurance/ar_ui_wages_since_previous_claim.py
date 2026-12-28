from policyengine_us.model_api import *


class ar_ui_wages_since_previous_claim(Variable):
    """Insured wages paid after the claim establishing the prior benefit year.

    PolicyEngine cannot derive claim-relative UI wages from annual data, so
    this is a direct input. It defaults to zero and must be supplied by a
    household calculator or reform for a succeeding-benefit-year claim.
    """

    value_type = float
    entity = Person
    label = "Arkansas UI wages since previous claim"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AR
    reference = (
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2023R%2FPublic%2FACT587.pdf#page=4",
    )
