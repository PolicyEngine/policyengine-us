from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    filed_in_dollars,
    from_income_year,
    return_agi,
    schedule_se,
    separate_returns,
    in_whole_dollars,
    whole_dollars,
    worksheet_step,
)
from policyengine_us.variables.gov.irs.tax.federal_income.alternative_minimum_tax.alternative_minimum_tax import (
    minimum_tax,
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


def tax_table_income(tax_unit, year):
    """The income that income_tax_main_rates taxes."""
    return max_(
        0,
        tax_unit("taxable_income_plus_section_911_exclusion", year)
        - tax_unit("capital_gains_excluded_from_taxable_income", year),
    )


def tax_in_table(income, filing_status, p):
    """The tax in the Tax Table's row for an income, in whole dollars."""
    income = np.round(np.asarray(income, dtype=float), 2)
    width = p.tax_table_row_width.calc(income)
    rows = where(width > 0, width, 1)
    middle = where(width > 0, (np.floor(income / rows) + 0.5) * rows, income)
    return whole_dollars(tax_at_main_rates(middle, filing_status, p.bracket))


def tax_table_difference(tax_unit, year, parameters):
    """The tax in the Form 1040 Tax Table less the tax at the rates themselves."""
    # A tax that was entered comes from the return already.
    if any(has_input_for_period(tax_unit.simulation, name, year) for name in TAX_LINES):
        return 0
    p = parameters(year).gov.irs.income
    filing_status = tax_unit("filing_status", year)

    def difference(income):
        at_rates = tax_at_main_rates(
            np.round(np.asarray(income, dtype=float), 2), filing_status, p.bracket
        )
        return tax_in_table(income, filing_status, p) - at_rates

    excluded = max_(0, tax_unit("foreign_earned_income_exclusion", year))
    return difference(tax_table_income(tax_unit, year)) - difference(excluded)


def minimum_tax_difference(tax_unit, year, parameters, difference):
    """The minimum tax with the tax in the Tax Table less the one at the rates."""
    # A minimum tax that was entered comes from the return already.
    if has_input_for_period(tax_unit.simulation, "alternative_minimum_tax", year):
        return 0
    at_rates = tax_unit("regular_tax_before_credits", year)
    in_table = at_rates + difference
    return minimum_tax(tax_unit, year, parameters, in_table) - minimum_tax(
        tax_unit, year, parameters, at_rates
    )


def filed_tax(tax_unit, period, year, parameters, sources):
    """Recompute deductions, minimum tax and credits on a Pell-only return."""
    p = parameters(year).gov.irs
    tax, deduction = schedule_se(tax_unit.members, year, p)
    inputs = {
        "adjusted_gross_income": return_agi(
            tax_unit, period, year, parameters, separated=True
        ),
        "self_employment_tax": tax,
        "self_employment_tax_ald_person": deduction,
    }
    with temporary_override_branch(
        tax_unit.simulation, "pell_grant_return", year, inputs
    ) as branch:
        unit = branch.populations["tax_unit"]
        if not any(has_input_for_period(branch, name, year) for name in TAX_LINES):
            income = tax_table_income(unit, year)
            if not has_input_for_period(branch, "taxable_income", year):
                # Line 13 (the business deduction) is itself a whole-dollar line.
                qbi = unit("qualified_business_income_deduction", year)
                income = max_(0, whole_dollars(income + qbi) - whole_dollars(qbi))
            table = tax_in_table(income, unit("filing_status", year), p.income)
            # Keep the return used to calculate the row intact. Mutating an
            # already read branch forces Core to restart the entire award.
            with temporary_override_branch(
                branch,
                "pell_grant_filed_tax",
                year,
                {"taxable_income": income, "income_tax_main_rates": table},
            ) as taxed:
                return tax_unit_non_dep_add(
                    taxed.populations["tax_unit"], year, sources
                )
        return tax_unit_non_dep_add(unit, year, sources)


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
        "pell_grant_worksheet_in_whole_dollars is true, line 16 comes from "
        "the Tax Table, as on the return. The minimum tax is worked out from "
        "that tax, and the credits come off the total. "
        "Otherwise the tax at the rates themselves stands in."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087oo/#c-1-A",
        "https://uscode.house.gov/us/usc/t26/s3/",
        "https://www.irs.gov/pub/irs-prior/i1040tt--2022.pdf#page=3",
        "https://uscode.house.gov/us/usc/t26/s55/",
        "https://www.irs.gov/pub/irs-prior/f6251--2022.pdf#page=1",
        "https://fsapartners.ed.gov/sites/default/files/2026-2027/2026-2027_Federal_Student_Aid_Handbook/_knowledge-center_fsa-handbook_2026-2027_application-and-verification-guide_ch2-filling-out-fafsa-form.pdf#page=26",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.ed.pell_grant.sai.allowances

        def amount(year):
            if year == period:
                return tax_unit_non_dep_add(tax_unit, year, p.income_tax_paid_sources)
            return separate_returns(
                tax_unit,
                year,
                [
                    *TAX_LINES,
                    "adjusted_gross_income",
                    "above_the_line_deductions",
                    "loss_ald",
                    "taxable_income",
                    "alternative_minimum_tax",
                ],
                lambda unit: line_24(unit, year),
            )

        def line_24(tax_unit, year):
            filed = filed_in_dollars(tax_unit, period, year, parameters)
            if np.any(filed):
                reported = filed_tax(
                    tax_unit, period, year, parameters, p.income_tax_paid_sources
                )
                if np.all(filed):
                    return worksheet_step(tax_unit, period, reported)
            tax = tax_unit_non_dep_add(tax_unit, year, p.income_tax_paid_sources)
            difference = tax_table_difference(tax_unit, year, parameters)
            moves = in_whole_dollars(tax_unit, period) & (difference != 0)
            if np.any(moves):
                # The minimum tax tops the tax in the table up to the tentative
                # minimum tax. The credits come off the total, up to that total.
                before_credits = max_(
                    0,
                    tax_unit("income_tax_before_credits", year)
                    + difference
                    + minimum_tax_difference(tax_unit, year, parameters, difference),
                )
                with temporary_override_branch(
                    tax_unit.simulation,
                    "pell_grant_tax_table",
                    year,
                    {"income_tax_before_credits": before_credits},
                ) as branch:
                    after_credits = branch.calculate(
                        "income_tax_before_refundable_credits", year
                    )
                at_rates = tax_unit("income_tax_before_refundable_credits", year)
                tax = where(moves, tax - at_rates + after_credits, tax)
            if np.any(filed):
                tax = where(filed, reported, tax)
            return worksheet_step(tax_unit, period, tax)

        # Form 1040 line 24 cannot be negative.
        return max_(0, from_income_year(tax_unit, period, amount))
