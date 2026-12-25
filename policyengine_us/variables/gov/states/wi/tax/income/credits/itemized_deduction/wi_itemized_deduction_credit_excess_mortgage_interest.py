from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_mortgage_interest_deduction import (
    _ny_qualified_loan_limit,
)
from policyengine_us.variables.household.expense.tax_unit.mortgage_interest_structure import (
    mortgage_interest_within_caps,
)


class wi_itemized_deduction_credit_excess_mortgage_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin mortgage interest adjustment for the itemized deduction credit"
    documentation = (
        "Wisconsin mortgage interest and points less the federal deduction. "
        "From 2026, Wisconsin applies section 163(h)(3) without subparagraph "
        "(F), including qualifying home equity debt and excluding interest "
        "on second homes outside Wisconsin."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://www.revenue.wi.gov/TaxForms2026/2026-Form1-inst.pdf#page=16",
        "https://www.revenue.wi.gov/Documents/2026-Fall-Tax-Update-Practitioners.pdf#page=7",
        "https://www.law.cornell.edu/uscode/text/26/163#h_3_C",
        # Item 7: section 163(h)(3), excluding subparagraph (F).
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/234-07-31-WTB.pdf#page=3",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/07/5",
    )

    def formula_2026(tax_unit, period, parameters):
        federal_interest = add(tax_unit, period, ["deductible_mortgage_interest"])
        simulation = tax_unit.simulation
        holder = simulation.get_holder("deductible_mortgage_interest")
        wisconsin_interest = mortgage_interest_within_caps(
            tax_unit, period, parameters, exclude_post_tcja_cap=True
        )
        federal_unit_interest = tax_unit(
            "deductible_mortgage_interest_tax_unit", period
        )
        # Preserve the acquisition-only calculation and supplied deductions.
        adjustment = max_(0, wisconsin_interest - federal_unit_interest)
        if not holder.is_derived(period, simulation.branch_name):
            adjustment = np.zeros_like(federal_interest)

        outside = tax_unit("second_home_is_out_of_state", period)
        equity = [
            tax_unit("first_home_non_acquisition_debt", period).astype(float),
            tax_unit("second_home_non_acquisition_debt", period).astype(float),
        ]
        balances = [
            tax_unit("first_home_mortgage_balance", period).astype(float),
            tax_unit("second_home_mortgage_balance", period).astype(float),
        ]
        # Remove the second loan before sharing either limit between homes.
        balances[1] = where(outside, 0, balances[1])
        equity[1] = where(outside, 0, equity[1])
        years = [
            tax_unit("first_home_mortgage_origination_year", period),
            tax_unit("second_home_mortgage_origination_year", period),
        ]
        values = [
            add(tax_unit, period, ["primary_residence_value"]),
            add(tax_unit, period, ["second_residence_value"]),
        ]
        p = parameters(period).gov.irs.deductions.itemized.interest.mortgage
        grandfathered = [
            where((year > 0) & (year <= p.grandfathered_origination_year), balance, 0)
            for balance, year in zip(balances, years)
        ]
        status = tax_unit("filing_status", period)
        # New York preserves the same IRC 163(h)(3)(C) limit and measures
        # the remaining equity on each residence separately.
        limits = parameters(
            period
        ).gov.states.ny.tax.income.deductions.itemized.interest
        qualified = _ny_qualified_loan_limit(
            grandfathered,
            [balance - old for balance, old in zip(balances, grandfathered)],
            years,
            equity,
            values,
            p.pre_tcja_cap[status],
            where(sum(equity) > 0, limits.home_equity_debt_limit[status], 0),
        )
        debt = sum(balances) + sum(equity)
        share = np.divide(qualified, debt, out=np.ones_like(debt), where=debt > 0)
        paid = add(
            tax_unit,
            period,
            [
                "home_mortgage_interest_tax_unit",
                "home_mortgage_points",
                "second_residence_mortgage_points",
            ],
        )
        primary = add(
            tax_unit, period, ["home_mortgage_interest", "home_mortgage_points"]
        )
        eligible = where(outside, primary, paid) * share
        return where(
            outside | (sum(equity) > 0), eligible - federal_interest, adjustment
        )
