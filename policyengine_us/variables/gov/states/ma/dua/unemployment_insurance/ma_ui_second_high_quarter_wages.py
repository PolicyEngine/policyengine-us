from policyengine_us.model_api import *


class ma_ui_second_high_quarter_wages(Variable):
    documentation = """
    Qualifying wages in the second-highest-paid base-period quarter. Leave out
    the wages that ma_ui_base_period_wages lists.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Massachusetts UI second-high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section1",
    )
    defined_for = StateCode.MA
