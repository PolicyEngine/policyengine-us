from policyengine_us.model_api import *


class co_ui_highest_consecutive_two_quarter_wages(Variable):
    documentation = """
    Largest sum of insured wages across any two consecutive quarters
    within the standard base period (§ 8-73-102(1)(a)). The two highest
    individual quarters need not be consecutive. PolicyEngine cannot
    derive quarterly wages from annual data, so this is a direct input.
    """

    value_type = float
    entity = Person
    label = "Colorado UI highest consecutive two-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CO
    reference = "https://olls.info/crs/crs2026-title-08.pdf#page=1319"
