from policyengine_us.model_api import *


class sc_ui_gross_weekly_earnings(Variable):
    """Gross wages payable with respect to a week of partial unemployment
    (§§ 41-27-370(1) and 41-35-60). PolicyEngine cannot derive weekly earnings
    from annual data, so this is a direct input: an average weekly amount
    during the unemployment spell, stored at the annual definition period.
    """

    value_type = float
    entity = Person
    label = "South Carolina UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
    )
