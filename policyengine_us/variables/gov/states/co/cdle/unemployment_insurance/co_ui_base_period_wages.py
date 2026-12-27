from policyengine_us.model_api import *


class co_ui_base_period_wages(Variable):
    documentation = """
    Total wages paid for insured work in the standard four-quarter base
    period. PolicyEngine cannot derive base-period wages from annual data,
    so this is a direct input rather than a computed value.
    """

    value_type = float
    entity = Person
    label = "Colorado UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CO
    reference = (
        # PDF pages 1319-1320, 1325, 1333.
        "https://olls.info/crs/crs2026-title-08.pdf#page=1319",
    )
