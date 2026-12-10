from policyengine_us.model_api import *


class ms_ui_quarters_with_wages(Variable):
    """Number of quarters (0 to 4) of the standard base period (§ 71-5-11 A;
    source-conflict candidate us-ms:ui-alternate-base-period) in which the
    claimant was paid wages for insured work, for the Miss. Code Ann.
    § 71-5-511(e) requirement of wages in at least two quarters. This is a
    direct input: PolicyEngine cannot derive quarterly wages from annual
    data. It defaults to zero, so the program is inert in microsimulation
    until supplied.
    """

    value_type = int
    entity = Person
    label = "Mississippi UI base period quarters with wages"
    definition_period = YEAR
    # Candidate: us-ms:ui-alternate-base-period
    default_value = 0
    defined_for = StateCode.MS
    reference = (
        # PDF pages 9, 88
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=9",
    )
