from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.md.tca.income.md_tca_countable_unearned_income import (
    annual_cents,
    child_by_age_or_school,
)


class md_tca_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Maryland TCA budgeted gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.07.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0300-Technical-Eligibility/0302%20Assistance%20Unit%20Composition%20rev%2011.22%20(1).doc",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc",
    )

    # Start with the November 2022 manual revision. Earlier years weren't checked.
    def formula_2022_11(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.md.tca.income
        parent = person("is_tax_unit_head_or_spouse", year)
        # Manual 302: a minor parent may head a family without tax roles.
        head = person("is_household_head", year)
        minor_parent = (
            head
            & person("is_parent", year)
            & (person.spm_unit.sum(head) == 1)
            & ~person.spm_unit.any(parent)
        )
        child = child_by_age_or_school(person, year, p) & ~(parent | minor_parent)
        excluded = (
            child
            | (person("ssi", period) > 0)
            | person("md_tca_excluded_adult_child", period)
        )
        wages, business = earnings_in_cents(person, period, parameters)
        annual = wages + business
        # A direct monthly total has no reliable breakdown. Zero can be padding.
        gross = "tanf_gross_earned_income"
        if has_input_for_period(person.simulation, gross, period):
            monthly = person(gross, period)
            reported = monthly != 0
            for month in year.get_subperiods(MONTH):
                if month != period and has_input_for_period(
                    person.simulation, gross, month
                ):
                    reported |= person(gross, month) != 0
            # A yearly entry arrives as twelve float32 twelfths. Restore whole
            # cents before dropping cents so a whole dollar isn't lost.
            annual = where(
                reported, np.round(annual_cents(monthly) * MONTHS_IN_YEAR), annual
            )
        return where(excluded, 0, budget_earnings(annual, p))


def earnings_in_cents(person, period, parameters):
    year = period.this_year
    wages = np.zeros(person.count, dtype=np.float64)
    profit = np.zeros_like(wages)
    for source in parameters(period).gov.hhs.tanf.cash.income.sources.earned:
        amount = annual_cents(person(source, year))
        if source in (
            "self_employment_income_before_lsr",
            "sstb_self_employment_income_before_lsr",
        ):
            profit += amount
        else:
            wages += amount
    receipts = person("md_tca_business_receipts", year)
    # Blank months share only the gross receipts left after reported months.
    reported = np.zeros_like(wages)
    blank = np.zeros_like(wages)
    for month in year.get_subperiods(MONTH):
        amount = person("md_tca_monthly_business_receipts", month)
        reported += where(amount >= 0, annual_cents(amount), 0)
        blank += amount < 0
    remaining = max_(annual_cents(receipts) - reported, 0)
    annualized = remaining * MONTHS_IN_YEAR / max_(blank, 1)
    # Gross receipts cannot be subtracted from net profit.
    business = where(receipts >= 0, annualized, max_(profit, 0))
    monthly = person("md_tca_monthly_business_receipts", period)
    business = where(monthly >= 0, annual_cents(monthly) * MONTHS_IN_YEAR, business)
    return wages, business


def budget_earnings(annual_cents_amount, p):
    # Manual 902: use the annual method when pay frequency is unknown.
    whole_dollars = np.trunc(annual_cents_amount / 100)
    weekly = np.trunc(whole_dollars / WEEKS_IN_YEAR)
    return weekly * p.budget_weeks_per_month
