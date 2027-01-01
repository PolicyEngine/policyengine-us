from policyengine_us.model_api import *


class sc_ccap_is_new_applicant(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Family is applying to South Carolina CCAP for the first time or after a break in service"
    documentation = (
        "Since December 1, 2025, South Carolina takes new applications only "
        "from families in a protected category. New families must enter true. "
        "Blank means continuing. For a new family of two earning $60,000 "
        "with a $6,000 bill in 2026, blank gives $1,240 instead of $0."
    )
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=114",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=7",
    )
