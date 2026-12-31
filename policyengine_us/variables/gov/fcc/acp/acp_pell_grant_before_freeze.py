from policyengine_us.model_api import *


class ACPPellGrantReceipt(Enum):
    UNREPORTED = "Receipt unknown"
    YES = "A member received the grant before the freeze"
    NO = "No member received the grant before the freeze"


class acp_pell_grant_before_freeze(Variable):
    value_type = Enum
    possible_values = ACPPellGrantReceipt
    default_value = ACPPellGrantReceipt.UNREPORTED
    entity = SPMUnit
    label = "Household received a 2023–24 Pell Grant before ACP enrollment froze"
    definition_period = YEAR
    documentation = (
        "For 2024, enter YES or NO for whether any member received a 2023–24 "
        "Pell Grant before February 8, 2024 (47 USC 1752(a)(6)(C), FCC DA "
        "24-23, paragraph 21). If omitted or UNREPORTED, a positive pell_grant "
        "entered for a member in 2023 qualifies the household. Otherwise the "
        "2024 grant remains a proxy. This affects only Pell eligibility. At "
        "the monthly caps with full May pass-through (FCC DA 24-342), the "
        "annual discount is $134 in Ohio or $335 on Tribal land in Arizona."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t47/s1752/#a_6",
        "https://docs.fcc.gov/public/attachments/DA-24-23A1.pdf#page=8",
        "https://docs.fcc.gov/public/attachments/DA-24-342A1.pdf#page=1",
    )
