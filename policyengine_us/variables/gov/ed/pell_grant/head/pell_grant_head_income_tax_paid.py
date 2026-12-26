from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    from_income_year,
    whole_dollars,
    worksheet_step,
)
from policyengine_us.variables.gov.irs.tax.federal_income.before_credits.tax_at_main_rates import (
    tax_at_main_rates,
)

# From Form 1040 line 16 to line 22.
TAX_LINES = [
    "income_tax_main_rates",
    "regular_tax_before_credits",
    "income_tax_before_surtax",
    "income_tax_before_credits",
    "income_tax_before_refundable_credits",
]


def tax_table_difference(tax_unit, year, parameters):
    """The tax in the Form 1040 Tax Table less the tax at the rates themselves."""
    # A tax that was entered comes from the return already.
    if any(has_input_for_period(tax_unit.simulation, name, year) for name in TAX_LINES):
        return 0
    p = parameters(year).gov.irs.income
    filing_status = tax_unit("filing_status", year)

    def difference(income):
        income = np.round(np.asarray(income, dtype=float), 2)
        width = p.tax_table_row_width.calc(income)
        rows = where(width > 0, width, 1)
        middle = where(width > 0, (np.floor(income / rows) + 0.5) * rows, income)
        return whole_dollars(
            tax_at_main_rates(middle, filing_status, p.bracket)
        ) - tax_at_main_rates(income, filing_status, p.bracket)

    # The amounts that income_tax_main_rates taxes.
    income = max_(
        0,
        tax_unit("taxable_income_plus_section_911_exclusion", year)
        - tax_unit("capital_gains_excluded_from_taxable_income", year),
    )
    excluded = max_(0, tax_unit("foreign_earned_income_exclusion", year))
    return difference(income) - difference(excluded)


class pell_grant_head_income_tax_paid(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Pell Grant head income tax paid"
    documentation = (
        "Federal income tax paid by a dependent student's parents, or by an "
        "independent student and spouse, as reported on Form 1040 line 24 "
        "(Formula A line 4 and Formulas B and C line 4 of the Student Aid "
        "Index formula). When "
        "pell_grant_uses_second_preceding_tax_year is true, line 16 comes from "
        "the Tax Table, as on the return. Otherwise the award year's tax at "
        "the rates themselves stands in."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087oo/#c-1-A",
        "https://uscode.house.gov/us/usc/t26/s3/",
        "https://www.irs.gov/pub/irs-prior/i1040tt--2022.pdf#page=3",
        "https://fsapartners.ed.gov/sites/default/files/2026-2027/2026-2027_Federal_Student_Aid_Handbook/_knowledge-center_fsa-handbook_2026-2027_application-and-verification-guide_ch2-filling-out-fafsa-form.pdf#page=26",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.ed.pell_grant.sai.allowances

        def line_24(year):
            tax = tax_unit_non_dep_add(tax_unit, year, p.income_tax_paid_sources)
            if year == period:
                return tax
            # Credits that leave no tax at the rates leave none in the table.
            after_credits = tax_unit("income_tax_before_refundable_credits", year)
            difference = max_(
                tax_table_difference(tax_unit, year, parameters), -after_credits
            )
            return worksheet_step(
                tax_unit, period, tax + where(after_credits > 0, difference, 0)
            )

        # Form 1040 line 24 cannot be negative.
        return max_(0, from_income_year(tax_unit, period, line_24))
