from policyengine_us.model_api import *


class ma_ui_base_period_wages(Variable):
    """Qualifying wages paid in the four completed base-period quarters.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Massachusetts UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section1",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section24",
    )
    defined_for = StateCode.MA
