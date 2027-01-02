from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class dc_investment_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal investment interest deduction for DC itemizers"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DC
    documentation = (
        "The federal Schedule A line 9 deduction. The formula uses current "
        "expenses and modeled portfolio income. Schedule D gains and losses "
        "are treated as investment gains and losses unless the annual "
        "noninvestment capital gain inputs identify them separately. Enter "
        "the allowable line 9 amount directly when it includes a Form 4952 "
        "carryforward or other amounts outside the modeled inputs. A "
        "deductible_interest_expense subtotal is assumed to include current "
        "investment expense and to exclude a separately reported carryforward. "
        "A reported interest_deduction with undisclosed mortgage interest is "
        "assumed to include allowable investment interest up to the reported "
        "total, with any balance treated as mortgage interest. "
        "Entered totals and subtotals include the interest_deduction unless "
        "they fall below interest plus charitable_deduction (plus entered "
        "salt_deduction for totals only) by more than the rounding margin. "
        "The margin is the larger of $5 and four float32 steps, capped at "
        "half the disallowed interest. For ambiguous entries, enter the "
        "allowed interest_deduction or leave the total or subtotal blank."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.04#(c)(2)(B)(ii)(II)",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec163.htm",
        # Form 4952, lines 1–8 and instructions, PDF pages 1 and 3–4.
        "https://www.irs.gov/pub/irs-prior/f4952--2025.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        # The return covers the filer and spouse. Expense paid cannot be negative.
        filers = ~tax_unit.members("is_tax_unit_dependent", period)
        expense = tax_unit.sum(
            filers * max_(0, tax_unit.members("non_mortgage_interest", period))
        )
        portfolio_income = tax_unit_non_dep_add(
            tax_unit,
            period,
            ["taxable_interest_income", "dividend_income", "estate_royalty_income"],
        )
        qualified_dividends = tax_unit_non_dep_add(
            tax_unit, period, ["qualified_dividend_income"]
        )
        gains = filer_schedule_d_lines(tax_unit, period)
        # Form 4952 lines 4d and 4e use only dispositions of investment property.
        noninvestment_short_term = tax_unit_non_dep_add(
            tax_unit, period, ["short_term_noninvestment_capital_gains"]
        )
        noninvestment_long_term = tax_unit_non_dep_add(
            tax_unit, period, ["long_term_noninvestment_capital_gains"]
        )
        net_gain = max_(
            0, gains.line_16 - noninvestment_short_term - noninvestment_long_term
        )
        short_term_gain = gains.line_7 - noninvestment_short_term
        long_term_gain = gains.line_15 - noninvestment_long_term
        net_long_term_gain = max_(0, long_term_gain - max_(0, -short_term_gain))
        net_capital_gain = min_(net_gain, net_long_term_gain)
        elected_income = tax_unit_non_dep_add(
            tax_unit, period, ["investment_income_elected_form_4952"]
        )
        election = min_(max_(0, elected_income), qualified_dividends + net_capital_gain)
        other_expenses = tax_unit_non_dep_add(tax_unit, period, ["investment_expenses"])
        net_investment_income = max_(
            0,
            portfolio_income
            - qualified_dividends
            + net_gain
            - net_capital_gain
            + election
            - other_expenses,
        )
        return min_(expense, net_investment_income)


def dc_investment_interest_adjustment(tax_unit, period, allowable_interest):
    """Replace the investment portion of Schedule A interest with line 9."""
    federal_interest = tax_unit("interest_deduction", period)
    raw_interest = add(tax_unit, period, ["non_mortgage_interest"])
    mortgage_interest = add(
        tax_unit,
        period,
        ["deductible_mortgage_interest", "deductible_mortgage_insurance_premiums"],
    )
    max_included = max_(0, raw_interest)
    simulation = tax_unit.simulation
    if has_input_for_period(simulation, "interest_deduction", period):
        mortgage_disclosed = (mortgage_interest != 0) | has_input_for_period(
            simulation, "deductible_mortgage_interest", period
        )
        max_included = where(
            mortgage_disclosed,
            max_(raw_interest, allowable_interest),
            allowable_interest,
        )
    included_interest = np.clip(
        federal_interest - mortgage_interest,
        min_(0, raw_interest),
        max_included,
    )
    return allowable_interest - included_interest


def dc_adjusted_itemized_amount(tax_unit, period, variable, adjustment):
    """Avoid removing disallowed interest twice from an entered amount."""
    amount = tax_unit(variable, period)
    if has_input_for_period(tax_unit.simulation, variable, period):
        parts = tax_unit("interest_deduction", period).astype(np.float64)
        parts += tax_unit("charitable_deduction", period)
        # Modeled SALT may differ from the amount on the return. A subtotal
        # excludes SALT altogether. Medical bills may include a dependent's.
        if (
            variable == "total_itemized_taxable_income_deductions"
            and has_input_for_period(tax_unit.simulation, "salt_deduction", period)
        ):
            parts += tax_unit("salt_deduction", period)
        amount_cents = np.rint(amount.astype(np.float64) * 100)
        parts_cents = np.rint(parts * 100)
        # Allow ten whole-dollar roundings or four steps of stored precision.
        steps = 4 * np.spacing(parts.astype(np.float32)).astype(np.float64)
        disallowed_cents = np.rint(-adjustment.astype(np.float64) * 100)
        margin_cents = min_(max_(5, steps) * 100, disallowed_cents / 2)
        adjustment = where(
            (adjustment < 0) & (parts_cents - amount_cents > margin_cents),
            0,
            adjustment,
        )
    return amount + adjustment


def dc_federal_itemization(tax_unit, period, adjustment):
    """Share the corrected Schedule A between the election and section 68."""
    simulation = tax_unit.simulation
    interest = tax_unit("interest_deduction", period)
    overrides = {"interest_deduction": interest + adjustment}
    total = "total_itemized_taxable_income_deductions"
    if has_input_for_period(simulation, total, period):
        overrides[total] = dc_adjusted_itemized_amount(
            tax_unit, period, total, adjustment
        )
    return get_override_branch(simulation, "dc_federal_itemization", period, overrides)
