from policyengine_us.model_api import *


class sc_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross wages payable with respect to a week of partial unemployment (S.C.
    Code §§ 41-27-370(1) and 41-35-60). PolicyEngine cannot derive weekly
    earnings from annual data, so this is a direct input: an average weekly
    amount during the unemployment spell, stored at the annual definition
    period. It defaults to zero, meaning no earnings while claiming.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.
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
