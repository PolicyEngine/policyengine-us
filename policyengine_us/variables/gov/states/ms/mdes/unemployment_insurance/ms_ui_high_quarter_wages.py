from policyengine_us.model_api import *


class ms_ui_high_quarter_wages(Variable):
    """Wages for insured work paid in the base-period quarter in which the
    claimant's total wages were highest. Miss. Code Ann. § 71-5-503 computes
    the weekly benefit amount from this figure, and § 71-5-511(e) requires it
    to be at least 26 times the minimum weekly benefit amount. The base period
    is the first four of the last five completed calendar quarters before the
    benefit year (§ 71-5-11 A). This is a direct input: PolicyEngine cannot
    derive quarterly wages from annual data. It defaults to zero, so the
    program is inert in microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Mississippi UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MS
    reference = (
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=9",
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=84",
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=88",
    )
