from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class dc_investment_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Investment interest allowed as a DC itemized deduction"
    documentation = (
        "Federal Form 4952 line 8 as used in DC Calculation F. Supply line 8 "
        "when the return includes carryforwards, investment expenses, or "
        "investment income that the model does not separately identify."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.04#(c)",
        "https://uscode.house.gov/us/usc/t26/s163/#d",
        "https://www.irs.gov/pub/irs-pdf/f4952.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        expense = tax_unit_non_dep_add(
            tax_unit, period, ["investment_interest_expense"]
        )
        if not (expense > 0).any():
            return tax_unit.empty_array()

        ordinary_income = tax_unit_non_dep_add(
            tax_unit, period, ["taxable_interest_income", "ordinary_dividend_income"]
        )
        qualified_dividends = tax_unit_non_dep_add(
            tax_unit, period, ["qualified_dividend_income"]
        )
        election = tax_unit_non_dep_add(
            tax_unit, period, ["investment_income_elected_form_4952"]
        )
        # Form 4952 lines 4d to 4g: net short-term gains count automatically.
        # Qualified dividends and net long-term gains count only if elected.
        gains = filer_schedule_d_lines(tax_unit, period)
        net_gain = max_(0, gains.line_16)
        net_capital_gain = min_(
            net_gain, max_(0, gains.line_15 - max_(0, -gains.line_7))
        )
        investment_income = (
            ordinary_income
            - qualified_dividends
            + net_gain
            - net_capital_gain
            + np.clip(election, 0, net_capital_gain + qualified_dividends)
        )
        return min_(max_(0, expense), max_(0, investment_income))
