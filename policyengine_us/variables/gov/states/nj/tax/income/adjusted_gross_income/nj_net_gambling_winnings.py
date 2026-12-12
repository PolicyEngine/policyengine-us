from policyengine_us.model_api import *


class nj_net_gambling_winnings(Variable):
    value_type = float
    entity = Person
    label = "New Jersey net gambling winnings"
    unit = USD
    documentation = (
        "A person's gambling winnings less the gambling losses New Jersey "
        "offsets against them (NJ-1040 line 24, category g), never below zero."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:5-1(g)
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-5-1/",
        # 2026 NJ-1040 instructions, line 24
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=21",
    )
    defined_for = StateCode.NJ
    adds = ["gambling_winnings"]
    subtracts = ["nj_gambling_loss_offset"]
