from policyengine_us.model_api import *


class nj_interest_income(Variable):
    value_type = float
    entity = Person
    label = "New Jersey interest income"
    unit = USD
    documentation = (
        "A person's taxable interest less the early withdrawal penalty New "
        "Jersey offsets against it (NJ-1040 line 16a, category e). Interest "
        "on U.S. obligations is still included here and is subtracted from "
        "New Jersey income separately."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:5-1(e)
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-5-1/",
        # 2026 NJ-1040 instructions, line 16a
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=12",
    )
    defined_for = StateCode.NJ
    adds = ["taxable_interest_income"]
    subtracts = ["nj_early_withdrawal_penalty_offset"]
