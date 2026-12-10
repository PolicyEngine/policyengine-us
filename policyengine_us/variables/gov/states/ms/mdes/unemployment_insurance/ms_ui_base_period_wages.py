from policyengine_us.model_api import *


class ms_ui_base_period_wages(Variable):
    """Total wages for insured work paid during the base period, the first
    four of the last five completed calendar quarters before the benefit year
    (Miss. Code Ann. § 71-5-11 A). Used in the § 71-5-511(e) test of 40 times
    the weekly benefit amount and the § 71-5-507 one-third cap on total
    benefits. This is a direct input: PolicyEngine cannot derive base-period
    wages from annual data. It defaults to zero, so the program is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Mississippi UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MS
    reference = (
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=9",
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=86",
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=88",
    )
