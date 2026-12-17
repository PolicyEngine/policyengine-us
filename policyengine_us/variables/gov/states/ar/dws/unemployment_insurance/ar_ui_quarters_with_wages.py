from policyengine_us.model_api import *


class ar_ui_quarters_with_wages(Variable):
    """Number of Arkansas base-period quarters with insured wages.

    PolicyEngine cannot derive quarterly UI wages from annual data, so this is
    a direct input. It defaults to zero and must be supplied by a household
    calculator or reform.
    """

    value_type = int
    entity = Person
    label = "Arkansas UI base period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AR
    reference = (
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2023R%2FPublic%2FACT587.pdf#page=4",
    )
