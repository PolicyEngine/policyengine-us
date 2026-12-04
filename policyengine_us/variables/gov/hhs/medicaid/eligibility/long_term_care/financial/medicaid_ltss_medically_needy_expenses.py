from policyengine_us.model_api import *


class medicaid_ltss_medically_needy_expenses(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS medically needy expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Additional monthly exclusions, post-eligibility deductions, and "
        "incurred medical expenses used in medically needy spenddown budgets "
        "(Washington WAC 182-513-1395 / 182-515-1508; Virginia DMAS "
        "M1460.700-.710; Pennsylvania 55 Pa. Code § 181.14 six-month MNO "
        "spenddown). This trusted input must already reflect applicable "
        "allowable expense categories, ordering, and documentation. In "
        "Washington, omit source receipts already removed by "
        "wa_medicaid_ltss_excluded_income (including modeled interest, "
        "dividends, SSI, and state public assistance) to avoid a duplicate "
        "deduction. A monthly formula resets this input to 0 in any month "
        "where it is not explicitly supplied so a one-time medical expense "
        "applied in one month never carries forward into later months."
    )
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1508",
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=204",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month medical expense from carrying into later months.
        return 0
