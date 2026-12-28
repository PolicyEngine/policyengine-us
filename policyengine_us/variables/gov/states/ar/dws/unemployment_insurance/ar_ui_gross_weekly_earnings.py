from policyengine_us.model_api import *


class ar_ui_gross_weekly_earnings(Variable):
    """Gross earnings for an Arkansas UI claimed week.

    PolicyEngine cannot derive a representative weekly amount from annual
    earnings data, so this is a direct input. It defaults to zero and must be
    supplied by a household calculator or reform.
    """

    value_type = float
    entity = Person
    label = "Arkansas UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AR
    reference = (
        "https://getpocketlaw.com/law/state_arkansas/section-11-10-503-weekly-benefits-for-partial-unemployment_d56b00187a03",
        "https://dws.arkansas.gov/wp-content/uploads/UI-Handbook-2026-Final.pdf#page=7",
    )
