from policyengine_us.model_api import *


class co_ui_claim_start_month(Variable):
    documentation = """
    Month in which the claimant establishes the benefit year (1-12).
    The caps change July 1 for newly established benefit years. PolicyEngine
    cannot derive the claim date from annual data, so this is a direct
    input. If not supplied (zero), use the rates in force on January 1.
    """

    value_type = int
    entity = Person
    label = "Colorado UI claim start month"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CO
    reference = (
        # PDF pages 1319-1320.
        "https://olls.info/crs/crs2026-title-08.pdf#page=1319",
        "https://uibestimator.coworkforce.com/",
    )
