from policyengine_us.model_api import *


class tn_ui_claim_start_month(Variable):
    """Month of the initial claim, a direct input PolicyEngine cannot derive from annual data."""

    value_type = int
    entity = Person
    label = "Tennessee UI initial claim start month"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TN
    reference = (
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=292",
    )
    documentation = (
        "Calendar month (1–12) in which the claimant's benefit year starts. "
        "A zero value represents unspecified timing and uses the first-half proxy."
    )
