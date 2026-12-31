from policyengine_us.model_api import *


class ar_ui_is_succeeding_benefit_year_claim(Variable):
    """Whether this is an Arkansas UI succeeding-benefit-year claim.

    PolicyEngine cannot derive UI claim history from annual data, so this is
    a direct input. It defaults to false and must be supplied by a household
    calculator or reform.
    """

    value_type = bool
    entity = Person
    label = "Arkansas UI succeeding benefit year claim"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.AR
    reference = (
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2023R%2FPublic%2FACT587.pdf#page=4",
    )
