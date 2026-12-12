from policyengine_us.model_api import *


class tn_ui_high_quarter_wages(Variable):
    """Wages for insured work paid in the highest quarter of the claimant's
    base period. PolicyEngine cannot derive quarterly wages from annual data,
    so this is a direct input rather than a computed value.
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
    )
