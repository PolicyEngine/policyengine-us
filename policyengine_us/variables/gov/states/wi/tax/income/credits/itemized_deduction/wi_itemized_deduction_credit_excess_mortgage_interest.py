from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_mortgage_interest_deduction import (
    _ny_qualified_loan_limit,
)


def _outside_purchase_share(tax_unit, period, paid, second_paid, federal_interest):
    outside = tax_unit("second_home_is_out_of_state", period)
    purchase = tax_unit("second_home_mortgage_balance", period).astype(float)
    debt = purchase + tax_unit("second_home_non_acquisition_debt", period)
    purchase_share = np.divide(purchase, debt, out=np.ones_like(debt), where=debt > 0)
    # Attribute missing federal interest to the first home only when it
    # has a purchase loan and no reported interest or points.
    missing_first_payment = (tax_unit("first_home_mortgage_balance", period) > 0) & (
        paid == second_paid
    )
    total = where(missing_first_payment, max_(paid, federal_interest), paid)
    second_share = np.divide(
        second_paid, total, out=np.zeros_like(paid), where=total > 0
    )
    # Without payments, only a sole outside purchase can be identified.
    sole_purchase = (
        (purchase > 0)
        & (tax_unit("first_home_mortgage_balance", period) == 0)
        & (tax_unit("first_home_non_acquisition_debt", period) == 0)
        & (tax_unit("second_home_non_acquisition_debt", period) == 0)
    )
    return where(
        outside, where(paid > 0, second_share * purchase_share, sole_purchase), 0
    )


def _payments(tax_unit, period):
    def total(name):
        return tax_unit.sum(np.round(tax_unit.members(name, period).astype(float), 2))

    primary = total("home_mortgage_interest") + total("home_mortgage_points")
    second = total("second_residence_mortgage_interest") + total(
        "second_residence_mortgage_points"
    )
    return primary + second, second


class wi_itemized_deduction_credit_excess_mortgage_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin mortgage interest adjustment for the itemized deduction credit"
    documentation = (
        "Wisconsin mortgage interest and points less the federal deduction. "
        "Exclude purchase or refinancing interest on out-of-state second "
        "homes. From 2026, apply section 163(h)(3) without subparagraph "
        "(F), including qualifying home equity debt."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://www.revenue.wi.gov/TaxForms2026/2026-Form1-inst.pdf#page=16",
        "https://www.revenue.wi.gov/Documents/2026-Fall-Tax-Update-Practitioners.pdf#page=7",
        "https://www.irs.gov/irb/2010-44_IRB#RR-2010-25",
        "https://www.revenue.wi.gov/TaxForms2021/2021-Form1-Inst.pdf#page=16",
        "https://www.revenue.wi.gov/TaxForms2025/2025-Form1-Inst.pdf#page=16",
        # Item 7: section 163(h)(3), excluding subparagraph (F).
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/234-07-31-WTB.pdf#page=3",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/07/5",
    )

    def formula(tax_unit, period, parameters):
        federal_interest = add(tax_unit, period, ["deductible_mortgage_interest"])
        paid, second_paid = _payments(tax_unit, period)
        return -federal_interest * _outside_purchase_share(
            tax_unit, period, paid, second_paid, federal_interest
        )

    def formula_2026(tax_unit, period, parameters):
        federal_interest = add(tax_unit, period, ["deductible_mortgage_interest"])
        paid, second_paid = _payments(tax_unit, period)
        equity = [
            tax_unit("first_home_non_acquisition_debt", period).astype(float),
            tax_unit("second_home_non_acquisition_debt", period).astype(float),
        ]
        balances = [
            tax_unit("first_home_mortgage_balance", period).astype(float),
            tax_unit("second_home_mortgage_balance", period).astype(float),
        ]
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
        limits = parameters(period).gov.states.wi.tax.income.credits.itemized_deduction
        qualified = _ny_qualified_loan_limit(
            grandfathered,
            [balance - old for balance, old in zip(balances, grandfathered)],
            years,
            equity,
            values,
            p.pre_tcja_cap[status],
            limits.home_equity_debt_limit[status],
        )
        debt = sum(balances) + sum(equity)
        share = np.divide(qualified, debt, out=np.ones_like(debt), where=debt > 0)
        # A deduction without gross payments is already limited. Apply the
        # debt fraction only to payments reported for this tax unit.
        # Allow for rounding in the single-precision federal deduction.
        allowed = where(paid + 0.05 >= federal_interest, paid * share, federal_interest)
        # Wisconsin's purchase limit is at least the federal limit, but
        # missing points could belong to an excluded second home.
        purchase_only = (
            (equity[0] == 0)
            & (equity[1] == 0)
            & ~tax_unit("second_home_is_out_of_state", period)
        )
        allowed = where(purchase_only, max_(allowed, federal_interest), allowed)
        excluded = _outside_purchase_share(
            tax_unit, period, paid, second_paid, federal_interest
        )
        return allowed * (1 - excluded) - federal_interest
