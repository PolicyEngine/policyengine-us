from policyengine_us.model_api import *


class tn_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross earnings during a week of partial unemployment. A direct input
    PolicyEngine cannot derive from annual data; stored at the annual
    definition period but representing an average weekly amount.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.
    """

    value_type = float
    entity = Person
    label = "Tennessee UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TN
    reference = (
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=291",
    )
