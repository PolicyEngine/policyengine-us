from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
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
        "whole dollars, and no entry says which one was filed. For the return "
        "in whole dollars, each income and each deduction above the line is "
        "rounded by itself. When the Tax Table gives the two returns "
        "different taxes, this is false: the tax stays at the rates "
        "themselves, the steps keep their cents and the earlier contribution "
        "table stays. A tax or a taxable income that is entered comes from "
        "the return, so the tax is known. But a taxable income in whole "
        "dollars leaves it false when the cents that are entered give an "
        "adjusted gross income of another whole dollar than that return's. "
        "Entering that adjusted gross income settles it."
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
        entered = {name: year for name in TAX_LINES}
        entered["pell_grant_head_income_tax_paid"] = period
        if any(
            has_input_for_period(tax_unit.simulation, name, when)
            for name, when in entered.items()
        ):
            return applies
        p = parameters(year).gov.irs

        def rounding(line):
            line = np.round(np.asarray(line, dtype=float), 2)
            return whole_dollars(line) - line

        # A return in whole dollars rounds the total of each line.
        added = 0  # to the adjusted gross income
        person = tax_unit.members
        not_dependent = ~person("is_tax_unit_dependent", year)
        for source in p.gross_income.sources:
            amount = max_(0, add(person, year, [source]))
            added = added + rounding(tax_unit.sum(not_dependent * amount))
        # An adjusted gross income from the return has the deductions in it.
        agi_entered = has_input_for_period(
            tax_unit.simulation, "adjusted_gross_income", year
        )
        if not agi_entered:
            for deduction in p.ald.deductions:
                amount = tax_unit_non_dep_add(
                    tax_unit,
                    year,
                    [deduction],
                    include_dependents=p.ald.filer_amounts_recorded_on_dependents,
                )
                added = added - rounding(amount)
        if has_input_for_period(tax_unit.simulation, "taxable_income", year):
            has_cents = rounding(tax_unit("taxable_income", year)) != 0
            agi = tax_unit("adjusted_gross_income", year)
            same_agi = whole_dollars(agi + added) == whole_dollars(agi)
            return applies & (agi_entered | has_cents | same_agi)
        in_cents = tax_table_income(tax_unit, year)
        excluded = tax_unit("capital_gains_excluded_from_taxable_income", year)
        in_dollars = max_(0, whole_dollars(in_cents + added - rounding(excluded)))
        filing_status = tax_unit("filing_status", year)
        return applies & (
            tax_in_table(in_cents, filing_status, p.income)
            == tax_in_table(in_dollars, filing_status, p.income)
        )
