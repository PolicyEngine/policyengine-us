from policyengine_us.model_api import *


class estate_income_net_investment_income_adjustment(Variable):
    value_type = float
    entity = Person
    label = "Estate and trust income net investment income adjustment"
    unit = USD
    documentation = (
        "The beneficiary's section 1411 adjustment from Schedule K-1 (Form "
        "1041) box 14 code H, entered on Form 8960 line 7. It is negative when "
        "part of estate_income is not net investment income, such as income "
        "from a retirement account that a trust passes through (§ 1411(c)(5)). "
        "It is positive only for a distribution from a section 1291 fund, CFC "
        "or QEF that is net investment income but not taxable income; it does "
        "not take an estate loss out of net investment income. With several "
        "K-1s, enter the sum of their code H "
        "amounts. The accompanying MAGI change is "
        "estate_income_niit_magi_adjustment."
    )
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://www.irs.gov/pub/irs-prior/i1041sk1--2024.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/i8960--2024.pdf#page=11",
        "https://www.ecfr.gov/current/title-26/section-1.1411-3#p-1.1411-3(e)(5)",
        "https://www.irs.gov/pub/irs-prior/i1041--2025.pdf#page=38",
    )
