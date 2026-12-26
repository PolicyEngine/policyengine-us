from policyengine_us.model_api import *


class tn_ui_high_quarter_wages(Variable):
    documentation = """
    Wages for insured work paid in the highest quarter of the claimant's base
    period. Use the quarters and the wages that tn_ui_base_period_wages
    describes: include pay from before an earlier benefit year began, assigned
    federal service on a claim based on it, and wages transferred on a
    combined-wage claim; put back pay in the quarter it was awarded for; and
    leave out seasonal pay only where that input's notes say so.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes, which can raise the weekly
    benefit amount.

    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value.
    """

    value_type = float
    entity = Person
    label = "Tennessee UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TN
    reference = (
        # PDF pages 285, 292
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=285",
        # Base period
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-218/",
    )
