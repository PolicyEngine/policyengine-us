from policyengine_us.model_api import *


class tn_ui_base_period_wages(Variable):
    """Total wages for insured work paid in the standard base period: the
    first four of the last five completed calendar quarters before the claim.
    PolicyEngine cannot derive base-period wages from annual data, so this is
    a direct input rather than a computed value.
    """

    value_type = float
    entity = Person
    label = "Tennessee UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TN
    reference = (
        "https://capitol.tn.gov/Bills/108/AmendmentPacks/2013-4-16_S_regular.pdf#page=41",
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=292",
        "https://lwdsupport.tn.gov/hc/en-us/articles/26108844265235-My-Monetary-Determination-letter-shows-a-base-period-What-is-a-base-period-and-how-does-it-affect-my-claim",
    )
