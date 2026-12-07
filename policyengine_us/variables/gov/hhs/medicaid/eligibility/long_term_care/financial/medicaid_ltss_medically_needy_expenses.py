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
        "across months when omitted, whereas Virginia and Pennsylvania only "
        "deduct expenses in months where explicitly supplied. In Virginia, "
        "report qualifying unpaid bills from prior to the current retroactive "
        "and prospective budget periods (12VAC30-110-1080(2)) in "
        "va_medicaid_ltss_prior_period_unpaid_medical_bills so they combine "
        "with projected non-acute institutional care expenses."
        "In Maryland, supply COMAR 10.09.24.10D(2)(f) "
        "current-eligibility medical deductions (Medicare/health insurance "
        "premiums, deductibles, coinsurance; non-covered necessary care) on "
        "md_medicaid_ltss_d2f_medical_expenses for L98 institutional LTC "
        "eligibility (COMAR 10.09.24.10D(6)); COMAR 10.09.24.10D(8) L99 "
        "spend-down covers non-LTSS medical services only (not LTC facility "
        "cost of care per Maryland Coverage Group Guide p. 9) and does not "
        "pass the institutional LTSS screen. "
        "A monthly formula resets this input to 0 in any month "
        "where it is not explicitly supplied so a one-time medical expense "
        "applied in one month never carries forward into later months."
    )
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1508",
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=204",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html",
    )
