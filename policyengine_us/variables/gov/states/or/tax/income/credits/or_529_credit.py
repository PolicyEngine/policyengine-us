from policyengine_us.model_api import *


class or_529_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon 529 plan contribution credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oregon.gov/dor/programs/individuals/pages/credits.aspx",
        # ORS 315.650
        "https://www.oregonlegislature.gov/bills_laws/ors/ors315.html",
        "https://www.oregon.gov/dor/forms/FormsPubs/publication-or-17_101-431_2025.pdf#page=119",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["or"].tax.income.credits.plan_529
        contributions = tax_unit("investment_in_529_plan", period)
        filing_status = tax_unit("filing_status", period)
        # ORS 315.650(8) gives each spouse filing separately a share of the
        # credit a joint return would allow, in proportion to their adjusted
        # gross income, and Publication OR-17 applies the percentage for the
        # couple's combined income. The model has no record of the other
        # spouse's contributions, so a separate filer keeps the maximum for
        # returns other than joint returns, which is half the joint maximum.
        # That equals the statutory share when the spouses have the same
        # income, as spouse_separate_adjusted_gross_income assumes unless it
        # is supplied, and the same contributions.
        agi = add(
            tax_unit,
            period,
            ["adjusted_gross_income", "spouse_separate_adjusted_gross_income"],
        )
        percentage = p.percentage.calc(agi, right=True)
        return min_(p.max_credit[filing_status], percentage * contributions)
