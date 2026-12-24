from policyengine_us.model_api import *


class ms_ui_base_period_wages(Variable):
    documentation = """
    Total wages for insured work paid during the base period, the first
    four of the last five completed calendar quarters before the benefit
    year (Miss. Code Ann. § 71-5-11 A). Supply wages from this standard base
    period; the alternate base period in MDES's Rapid Response guide is not
    modeled. On a claim based on federal civilian or qualifying military
    service, the federal service assigned to Mississippi counts as if
    Mississippi law covered it (5 U.S.C. §§ 8502(b) and 8521; ms_ui says which
    military amount to enter). Used in the § 71-5-511(e) test of 40 times the
    weekly benefit amount and the § 71-5-507 one-third cap on total benefits.
    This is a direct input: PolicyEngine cannot derive base-period wages from
    annual data. It defaults to zero, so the program is inert in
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
        # PDF pages 9, 86, 88
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=9",
        "https://mdes.ms.gov/media/444391/rapidresponseresourcebook_web.pdf#page=23",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
