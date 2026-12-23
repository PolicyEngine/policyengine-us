from policyengine_us.model_api import *


class ma_ui_quarters_with_wages(Variable):
    documentation = """
    Number of base-period quarters with qualifying wages. Leave out the wages
    that ma_ui_base_period_wages lists.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "Massachusetts UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section1",
    )
    defined_for = StateCode.MA
