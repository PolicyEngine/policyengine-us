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


def benchmark_plan_credit(tax_unit, period, parameters):
    """Return California's yearly credit for the benchmark plan, or zero elsewhere.

    Take-up uses the yearly benchmark price. Neither a cheaper selected
    plan nor a change in prices within the year changes that decision.
    """
    income = max_(0, tax_unit("aca_magi", period))
    contribution = income * tax_unit("aca_required_contribution_percentage", period)
    p = parameters(period).gov.contrib.aca.minimum_premium
    if p.in_effect:
        contribution = max_(contribution, p.amount * MONTHS_IN_YEAR)
    eligible = add(tax_unit, period, ["is_aca_ptc_eligible"]) > 0
    return where(
        uses_coverage_month_credit(tax_unit, period) & eligible,
        max_(0, tax_unit("aca_ptc_slcsp", period) - contribution),
        0,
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

        p = parameters(year).gov.contrib.aca.minimum_premium
        minimum = p.amount if p.in_effect else 0

        return min_(max_(0, benchmark - contribution), max_(0, enrolled - minimum))


def monthly_values(tax_unit, months, name):
    return np.stack([tax_unit(name, month) for month in months])


def creditable_premiums(tax_unit, months):
    """Return the enrolled premiums of the months that have a benchmark plan."""
    return where(
        monthly_values(tax_unit, months, "aca_ptc_slcsp") > 0,
        monthly_values(tax_unit, months, "aca_ptc_coverage_family_premium_by_month"),
        0,
    ).astype(np.float64)


def applied_aca_ptc_by_month(tax_unit, period):
    """Allocate the annual federal award across coverage months.

    Use the monthly credits as weights. When a month fills up, redistribute
    the remainder across months that still have room. If their estimated
    credits are zero, allocate by their remaining enrollment premiums.
    """
    credit = max_(0, tax_unit("aca_ptc", period))
    months = period.get_subperiods(MONTH)
    estimates = monthly_values(
        tax_unit, months, "aca_ptc_before_filing_gate_by_month"
    ).astype(np.float64)
    capacity = creditable_premiums(tax_unit, months)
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


def paid_coverage_month_credit(tax_unit, period, *, check_enrollment=False):
    """Return the credits for the Marketplace months of a unit that takes up coverage.

    Reported months of family Medicaid have no dates. They limit how many
    months the credit pays for, so a month that already has no premium isn't
    taken off a second time.
    """
    applied = applied_aca_ptc_by_month(tax_unit, period)
    # Enrollment itself reads assigned credit. Only a stored answer can
    # restrict the used credit, and an entered premium still counts.
    if check_enrollment and has_input_for_period(
        tax_unit.simulation, "enrolls_in_aca_marketplace", period
    ):
        enrolled = tax_unit("enrolls_in_aca_marketplace", period)
        for index, month in enumerate(period.get_subperiods(MONTH)):
            supplied = enrolled.copy()
            for name, date in (
                ("monthly_selected_marketplace_plan_premium_proxy", month),
                ("selected_marketplace_plan_premium_proxy", period),
                ("monthly_enrolled_coverage_family_premium", month),
                ("aca_ptc_coverage_family_premium", period),
            ):
                if has_input_for_period(tax_unit.simulation, name, date):
                    supplied |= tax_unit(name, date) >= 0
            applied[index] *= supplied
    premiums = creditable_premiums(tax_unit, period.get_subperiods(MONTH))
    premium_months = max_(1, (premiums > 0).sum(axis=0))
    share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
    paid = min_(1, MONTHS_IN_YEAR * share / premium_months)
    return applied.sum(axis=0) * paid * tax_unit("effective_takes_up_aca", period)


def used_coverage_month_credit(tax_unit, period, parameters, annual_formula):
    use_monthly = uses_coverage_month_credit(tax_unit, period)
    if not use_monthly.any():
        return annual_formula(tax_unit, period, parameters)

    used = paid_coverage_month_credit(tax_unit, period, check_enrollment=True)
    if use_monthly.all():
        return used
    return where(use_monthly, used, annual_formula(tax_unit, period, parameters))
