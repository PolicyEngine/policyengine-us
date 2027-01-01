from policyengine_us.model_api import *


class sd_ui_second_high_quarter_wages(Variable):
    documentation = """
    Second-highest total wages for insured work paid in one quarter of the base
    period of the claim being modeled. No South Dakota formula reads this
    input, so it changes no result and can stay at zero. If you do enter it,
    use the quarters and wages that sd_ui_base_period_wages describes. In a
    later year without its own value, it grows with incomes.

    Direct input; annual data cannot derive South Dakota base-period quarters.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI second-highest-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
