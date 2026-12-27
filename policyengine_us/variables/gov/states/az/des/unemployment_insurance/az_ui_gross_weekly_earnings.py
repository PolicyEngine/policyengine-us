from policyengine_us.model_api import *


class az_ui_gross_weekly_earnings(Variable):
    """Gross earnings payable for a claimed week.

    This is a direct input because PolicyEngine cannot derive earnings in a
    claimed week from annual data. The annual formula applies the same amount
    to each claimed week.
    """

    value_type = float
    entity = Person
    label = "Arizona UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/23/00621.htm",
        "https://www.azleg.gov/ars/23/00779.htm",
    )
