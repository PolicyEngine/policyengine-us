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
        "expenses and modeled portfolio income. Enter the allowable line 9 "
        "amount directly when it includes a Form 4952 carryforward or other "
        "amounts outside the modeled inputs."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.04#(c)(2)(B)(ii)(II)",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec163.htm",
        # Form 4952, lines 1–8 and instructions, PDF pages 1–2.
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
        net_gain = max_(0, gains.line_16)
        net_long_term_gain = max_(0, gains.line_15 - max_(0, -gains.line_7))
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
