from policyengine_us.model_api import *


class ms_health_savings_account_adjustment(Variable):
    value_type = float
    entity = Person
    label = "Mississippi health savings account adjustment"
    unit = USD
    documentation = (
        "Each spouse's health savings account deduction (Form 80-105, the "
        "health savings account line of the adjustments, Column A for the "
        "taxpayer and Column B for the spouse). Mississippi excludes the "
        "amounts contributed to a health savings account from the account "
        "holder's gross income, so the tax unit's deduction is attributed once, "
        "to the account holders, rather than repeated for every member. The "
        "head and spouse get their own health_savings_account_ald_person "
        "amounts, scaled to sum to the tax unit's deduction; without them, the "
        "head and spouse each take half, whichever is labelled head, since the "
        "account holder is unknown. A tax unit dependent has no deduction on "
        "this return."
    )
    definition_period = YEAR
    reference = (
        # Miss. Code Ann. § 27-7-15(4)(aa), as reprinted in 2026 H.B. 489
        "https://billstatus.ls.state.ms.us/documents/2026/pdf/HB/0400-0499/HB0489PS.pdf#page=11",
        # Health Savings Accounts Act, Miss. Code Ann. §§ 83-62-1 to 83-62-9,
        # enacted by S.B. 2633 (2005); section 3(2) is the exclusion
        "https://billstatus.ls.state.ms.us/documents/2005/pdf/SB/2600-2699/SB2633SG.pdf#page=4",
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80105228.pdf#page=2",
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80100251%202.pdf#page=6",
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80100251%202.pdf#page=13",
    )
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        filer_share = person_share_of_tax_unit_amount(
            person,
            period,
            "health_savings_account_ald",
            "health_savings_account_ald_person",
            split_between_spouses=True,
        )
        # The tax unit's deduction is the head's and spouse's. A dependent who
        # holds an account reports it on their own Mississippi return, not
        # this one (and has no federal deduction, 26 USC 223(b)(6)).
        return where(person("is_tax_unit_dependent", period), 0, filer_share)
