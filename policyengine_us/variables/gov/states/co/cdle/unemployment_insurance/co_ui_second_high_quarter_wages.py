from policyengine_us.model_api import *


class co_ui_second_high_quarter_wages(Variable):
    documentation = """
    Insured wages paid in the second highest individual base-period
    quarter, before the quarterly wage-credit cap in § 8-73-104(1).
    PolicyEngine cannot derive quarterly wages from annual data, so this
    is a direct input rather than a computed value.
    """

    value_type = float
    entity = Person
    label = "Colorado UI second high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CO
    reference = "https://olls.info/crs/crs2026-title-08.pdf#page=1325"
