from policyengine_us.model_api import *


def uses_coverage_month_credit(tax_unit, period):
    # The federal coverage-month calculation starts in California in 2027.
    return tax_unit.household("state_code", period) == StateCode.CA


def coverage_month_credit_before_filing(tax_unit, period, parameters, annual_formula):
    use_monthly = uses_coverage_month_credit(tax_unit, period)
    if not use_monthly.any():
        return annual_formula(tax_unit, period, parameters)
    monthly_credit = add(tax_unit, period, ["aca_ptc_before_filing_gate_by_month"])
    if use_monthly.all():
        return monthly_credit
    return where(
        use_monthly, monthly_credit, annual_formula(tax_unit, period, parameters)
    )


class aca_ptc_before_filing_gate_by_month(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA premium tax credit before the filing condition by month"
    unit = USD
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)"
    defined_for = "is_aca_ptc_eligible"

    def formula(tax_unit, period, parameters):
        year = period.this_year
        income = max_(0, tax_unit("aca_magi", year))
        percentage = tax_unit("aca_required_contribution_percentage", year)
        contribution = income * percentage / MONTHS_IN_YEAR
        benchmark = tax_unit("aca_ptc_slcsp", period)
        enrolled = tax_unit("aca_ptc_coverage_family_premium_by_month", period)

        minimum = 0
        if (
            "aca_ptc_minimum_premium"
            in tax_unit.simulation.tax_benefit_system.variables
        ):
            minimum = tax_unit("aca_ptc_minimum_premium", year) / MONTHS_IN_YEAR

        return min_(max_(0, benchmark - contribution), max_(0, enrolled - minimum))


def applied_aca_ptc_by_month(tax_unit, period):
    """Allocate the annual federal award across coverage months.

    Use the monthly credits as weights. When a month fills up, redistribute
    the remainder across months that still have room. If their estimated
    credits are zero, allocate by their remaining enrollment premiums.
    """
    credit = max_(0, tax_unit("aca_ptc", period))
    months = period.get_subperiods(MONTH)
    estimates = np.stack(
        [tax_unit("aca_ptc_before_filing_gate_by_month", month) for month in months]
    ).astype(np.float64)
    capacity = np.stack(
        [
            where(
                tax_unit("aca_ptc_slcsp", month) > 0,
                tax_unit("aca_ptc_coverage_family_premium_by_month", month),
                0,
            )
            for month in months
        ]
    ).astype(np.float64)
    remaining = min_(credit, capacity.sum(axis=0))
    applied = np.zeros_like(estimates)
    for _ in months:
        room = capacity - applied
        weights = where(room > 0, estimates, 0)
        weights = where(weights.sum(axis=0) > 0, weights, room)
        total = weights.sum(axis=0)
        portion = np.divide(
            weights * remaining, total, out=np.zeros_like(weights), where=total > 0
        )
        portion = min_(portion, room)
        applied += portion
        remaining = max_(0, remaining - portion.sum(axis=0))
        if not (remaining > 1e-9).any():
            break
    return applied


def used_coverage_month_credit(tax_unit, period, parameters, annual_formula):
    use_monthly = uses_coverage_month_credit(tax_unit, period)
    if not use_monthly.any():
        return annual_formula(tax_unit, period, parameters)

    takes_up = tax_unit("takes_up_aca_if_eligible", period)
    used = applied_aca_ptc_by_month(tax_unit, period).sum(axis=0) * takes_up
    if use_monthly.all():
        return used
    return where(use_monthly, used, annual_formula(tax_unit, period, parameters))
