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
        "deduction. Washington preserves recurring-expense carry-forward "
        "across months when omitted, whereas Virginia, Pennsylvania and Utah "
        "deduct expenses only in months where explicitly supplied. In Utah, "
        "include health insurance premiums the resident pays from their "
        "own funds for their own coverage. In Virginia, "
        "report qualifying unpaid bills from prior to the current retroactive "
        "and prospective budget periods (12VAC30-110-1080(2)) in "
        "va_medicaid_ltss_prior_period_unpaid_medical_bills so they combine "
        "with projected non-acute institutional care expenses."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R414-304-11",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1508",
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=204",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html",
    )
