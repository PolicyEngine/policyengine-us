from policyengine_us.model_api import *


class ma_ui_gross_weekly_earnings(Variable):
    """Direct input PolicyEngine cannot derive from annual data. Supply the
    claimant's gross earnings in a representative claimed week.
    """

    value_type = float
    entity = Person
    label = "Massachusetts UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section29",
    )
