from policyengine_us.model_api import *


class medicaid_ltss_countable_interest_and_dividend_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS countable interest and dividend income on excluded resources"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly interest or dividend income included in reported or annual "
        "interest/dividend income that is NOT excluded under 42 U.S.C. "
        "§ 1382a(b)(23) / 20 CFR § 416.1124(c)(22) because it is earned on "
        "a resource excluded under 42 U.S.C. § 1382b(a) without an applicable "
        "SSI income exclusion (for example, interest on an installment note "
        "from the sale of an excluded home under 20 CFR § 416.1212(h), "
        "paid-out burial-space-agreement interest, or interest on retained "
        "retroactive Title II/SSI benefits during their 9-month exclusion per "
        "SSA POMS SI 01130.600 § E and SI 00830.500). Subtracted from the "
        "SSI-methodology interest/dividend exclusion in Pennsylvania and "
        "Virginia medically needy spenddown budgets."
    )
    reference = "https://www.ssa.gov/OP_Home/ssact/title16b/1612.htm"
