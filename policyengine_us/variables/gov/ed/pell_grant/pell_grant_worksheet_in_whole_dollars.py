from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    entered,
    filed_in_dollars,
    separate_returns,
    uses_earlier_year,
    whole_dollars,
)
from policyengine_us.variables.gov.ed.pell_grant.head.pell_grant_head_income_tax_paid import (
    TAX_LINES,
    tax_in_table,
    tax_table_income,
)


class pell_grant_worksheet_in_whole_dollars(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Pell Grant worksheet is in whole dollars, with the tax in the Tax Table"
    documentation = (
        "True when pell_grant_uses_second_preceding_tax_year applies and the "
        "tax on that year's return is known. A return can be in cents or in "
        "whole dollars. Without a known filing choice, when the Tax "
        "Table gives the two returns different taxes, this is false: the tax "
        "stays at the rates themselves, the steps keep their cents and the "
        "earlier contribution table stays. A tax or a taxable income that is "
        "entered comes from the return, so the tax is known."
    )
    definition_period = YEAR
    reference = (
        "https://www.irs.gov/pub/irs-prior/i1040gi--2022.pdf#page=23",
        "https://www.irs.gov/pub/irs-prior/i1040tt--2022.pdf#page=3",
    )

    def formula(tax_unit, period, parameters):
        applies = uses_earlier_year(tax_unit, period)
        if not np.any(applies):
            return applies
        year = period.offset(-2, "year")
        known = filed_in_dollars(tax_unit, period, year, parameters) | entered(
            tax_unit, "pell_grant_head_income_tax_paid", period
        )
        for name in [*TAX_LINES, "taxable_income"]:
            known |= entered(tax_unit, name, year)
        if np.all(known | ~applies):
            return applies
        same_row = separate_returns(
            tax_unit,
            year,
            ["adjusted_gross_income", "taxable_income"],
            lambda unit: same_tax(unit, year, parameters),
        )
        return applies & (known | same_row)


def same_tax(tax_unit, year, parameters):
    p = parameters(year).gov.irs

    def rounding(line):
        line = np.round(np.asarray(line, dtype=float), 2)
        return whole_dollars(line) - line

    # A return in whole dollars rounds the total of each line.
    in_cents = tax_table_income(tax_unit, year)
    in_dollars = in_cents - rounding(
        tax_unit("capital_gains_excluded_from_taxable_income", year)
    )
    person = tax_unit.members
    not_dependent = ~person("is_tax_unit_dependent", year)
    for source in p.gross_income.sources:
        amount = max_(0, add(person, year, [source]))
        in_dollars = in_dollars + rounding(tax_unit.sum(not_dependent * amount))
    in_dollars = max_(0, whole_dollars(in_dollars))
    filing_status = tax_unit("filing_status", year)
    return tax_in_table(in_cents, filing_status, p.income) == tax_in_table(
        in_dollars, filing_status, p.income
    )
