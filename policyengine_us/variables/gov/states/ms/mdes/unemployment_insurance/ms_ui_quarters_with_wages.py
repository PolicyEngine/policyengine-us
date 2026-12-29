from policyengine_us.model_api import *


class ms_ui_quarters_with_wages(Variable):
    documentation = """
    Number of quarters (0 to 4) of the standard base period (§ 71-5-11 A) in
    which the claimant was paid wages for insured work, for the Miss. Code
    Ann. § 71-5-511(e) requirement of wages in at least two quarters. The
    alternate base period in MDES's Rapid Response guide is not modeled. On a
    claim based on federal civilian or qualifying military service, the
    federal service assigned to Mississippi counts as if Mississippi law
    covered it (5 U.S.C. §§ 8502(b) and 8521). This is a direct input:
    PolicyEngine cannot derive quarterly wages from annual data. It defaults
    to zero, so the program is inert in microsimulation until supplied.
    """

    value_type = int
    entity = Person
    label = "Mississippi UI base period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MS
    reference = (
        # PDF pages 9, 88
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=9",
        "https://mdes.ms.gov/media/444391/rapidresponseresourcebook_web.pdf#page=23",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
