from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.state_and_local_sales_or_income_tax import (
    filer_state_and_local_income_tax,
)


class net_investment_income_state_income_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "State and local income tax deducted from net investment income"
    unit = USD
    documentation = (
        "Form 8960 line 9b: the share of an itemizer's deducted state and "
        "local income tax that is allocable to investment income. The share is "
        "gross investment income (line 8) over adjusted gross income, the "
        "ratio Treas. Reg. 1.1411-4(g)(1) gives as a reasonable method. "
        "Filers who take the standard deduction or deduct sales tax have "
        "none. Treas. Reg. 1.1411-4(f)(3)(iii) lists income taxes only, so "
        "property taxes are left out, although the 2025 Form 8960 "
        "instructions also allow them. No source says how to split a SALT "
        "deduction at its cap; the model counts income tax first."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s1411/#c-1-B",
        "https://www.ecfr.gov/current/title-26/section-1.1411-4#p-1.1411-4(f)(3)(iii)",
        "https://www.ecfr.gov/current/title-26/section-1.1411-4#p-1.1411-4(f)(7)",
        "https://www.ecfr.gov/current/title-26/section-1.1411-4#p-1.1411-4(g)(1)",
        "https://www.irs.gov/pub/irs-prior/i8960--2017.pdf#page=14",
        "https://www.irs.gov/pub/irs-prior/i8960--2025.pdf#page=17",
    )

    def formula(tax_unit, period, parameters):
        income_tax = max_(0, filer_state_and_local_income_tax(tax_unit, period))
        sales_tax = tax_unit("state_and_local_sales_tax", period)
        election = tax_unit("state_and_local_tax_election", period)
        elections = election.possible_values
        # Without a reported election, Schedule A line 5a takes the larger tax.
        deducts_income_tax = (election == elections.INCOME_TAX) | (
            (election == elections.NOT_REPORTED) & (income_tax >= sales_tax)
        )
        # Only tax the filer deducted counts, so the SALT cap applies.
        deducted = where(
            tax_unit("tax_unit_itemizes", period) & deducts_income_tax,
            min_(income_tax, tax_unit("salt_deduction", period)),
            0,
        )
        sources = parameters(period).gov.irs.investment.income.sources
        gross_income = max_(0, tax_unit_non_dep_add(tax_unit, period, sources))
        agi = tax_unit("adjusted_gross_income", period)
        share = np.divide(gross_income, agi, out=np.zeros_like(agi), where=agi > 0)
        # Section 68 can reduce itemized deductions: Reg. 1.1411-4(f)(7) limits
        # the amount to the itemized deductions left after that reduction.
        return min_(
            deducted * min_(1, share),
            tax_unit("itemized_taxable_income_deductions", period),
        )
