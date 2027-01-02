from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    coverage_month_credit_before_filing,
    monthly_values,
)


def annual_credit_before_filing(tax_unit, period, parameters):
    # The benchmark for the coverage family (26 CFR 1.36B-3(f)), which
    # leaves out an enrollee who can be claimed on another return.
    plan_cost = tax_unit("aca_ptc_slcsp", period)
    # Form 8962 line 3: "If the total is less than zero, enter -0-".
    income = max_(0, tax_unit("aca_magi", period))
    applicable_figure = tax_unit("aca_required_contribution_percentage", period)
    contribution = income * applicable_figure
    annual = max_(0, plan_cost - contribution)
    # 26 CFR 1.36B-3(g)(1): a shortfall in one month cannot reduce
    # another month's credit. Keep the original precision for flat prices.
    benchmarks = monthly_values(tax_unit, period.get_subperiods(MONTH), "aca_ptc_slcsp")
    varying = np.ptp(benchmarks, axis=0) > 0
    monthly = max_(0, benchmarks - contribution / MONTHS_IN_YEAR)
    return where(varying, monthly.sum(axis=0, dtype=np.float64), annual)


class aca_ptc_before_filing_gate(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA premium tax credit before the filing condition"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#b",
        "https://www.irs.gov/pub/irs-prior/i8962--2014.pdf#page=5",
        "https://www.irs.gov/pub/irs-prior/i8962--2015.pdf#page=7",
        "https://www.irs.gov/pub/irs-prior/i8962--2016.pdf#page=6",
        "https://www.irs.gov/pub/irs-prior/i8962--2017.pdf#page=6",
        "https://www.irs.gov/pub/irs-prior/i8962--2018.pdf#page=6",
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
    )
    documentation = (
        "The premium tax credit the tax unit could claim on a return: the "
        "sum of positive monthly benchmark amounts above one twelfth of "
        "the required contribution. aca_ptc is this "
        "amount for a tax unit that files a return claiming it. The IRS instructs "
        "filers to enter zero when combined MAGI is negative, in every year, "
        "so a negative MAGI never raises the credit above the benchmark."
    )
    defined_for = "is_aca_ptc_eligible"

    def formula(tax_unit, period, parameters):
        return 0

    def formula_2014(tax_unit, period, parameters):
        return annual_credit_before_filing(tax_unit, period, parameters)

    def formula_2018(tax_unit, period, parameters):
        return annual_credit_before_filing(tax_unit, period, parameters)

    def formula_2027(tax_unit, period, parameters):
        return coverage_month_credit_before_filing(
            tax_unit, period, parameters, annual_credit_before_filing
        )
