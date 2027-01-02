from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    monthly_values,
    uses_coverage_month_credit,
)


class aca_ptc_for_marketplace_months(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Available premium tax credit for Marketplace months"
    reference = "https://uscode.house.gov/us/usc/t26/s36B/"

    def formula(tax_unit, period, parameters):
        annual = tax_unit("aca_ptc", period)
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        matches, credits = matched_monthly_credits(tax_unit, period, annual, share)
        total = np.zeros(tax_unit.count)
        for credit in credits.values():
            total += credit
        # When the benchmark itself covers exactly the remaining months,
        # the annual sum already excludes the family's Medicaid months.
        partial = (annual > 0) & (share > 0) & (share < 1)
        if (
            (partial & np.logical_not(matches)).any()
            and not has_input_for_period(tax_unit.simulation, "aca_ptc", period)
            and not parameters(period).gov.contrib.aca.minimum_premium.in_effect
        ):
            benchmarks = monthly_values(
                tax_unit, period.get_subperiods(MONTH), "aca_ptc_slcsp"
            )
            aligned = (benchmarks > 0).sum(axis=0) == np.rint(share * MONTHS_IN_YEAR)
            if period.start.year >= 2027:
                aligned &= ~uses_coverage_month_credit(tax_unit, period)
            share = where(partial & aligned, 1, share)
        return where(matches, total, annual * share)


def matched_monthly_credits(tax_unit, period, annual, share, *, cap_by_month=False):
    """Return the matching units and the credits for entered plan months.

    The credits stand before the premium cap, except in California from 2027,
    where each month's award already includes it.
    """
    candidate = (annual > 0) & ((share < 1) | cap_by_month)
    sim = tax_unit.simulation
    if not candidate.any() or has_input_for_period(sim, "aca_ptc", period):
        return False, {}

    # The premium formula depends on assigned credit through enrollment.
    # Only read inputs, which can include zeros for unrelated tax units.
    premium = "monthly_selected_marketplace_plan_premium_proxy"
    covered = {
        month: tax_unit(premium, month) > 0
        for month in period.get_subperiods(MONTH)
        if has_input_for_period(sim, premium, month)
    }
    if not covered:
        return False, {}
    count = np.sum(list(covered.values()), axis=0)
    matches = candidate & (share < 1) & (count == np.rint(share * MONTHS_IN_YEAR))
    # Without Medicaid, only the used credit needs the monthly premium
    # limit. A zero price is known, but a missing price is not.
    if len(covered) == MONTHS_IN_YEAR:
        prices = monthly_values(tax_unit, covered, premium)
        benchmarks = monthly_values(tax_unit, covered, "aca_ptc_slcsp")
        known = candidate & (prices >= 0).all(axis=0) & (count > 0)
        remaining = np.rint(share * MONTHS_IN_YEAR)
        # The benchmark identifies every month outside family Medicaid.
        # A household may pay for only a subset of those months.
        matches |= (
            known
            & (share > 0)
            & (share < 1)
            & (count < remaining)
            & ((benchmarks > 0).sum(axis=0) == remaining)
            & ((prices == 0) | (benchmarks > 0)).all(axis=0)
        )
        if cap_by_month:
            matches |= known & (share == 1) & (np.ptp(benchmarks, axis=0) > 0)
    if not matches.any():
        return False, {}

    income = max_(0, tax_unit("aca_magi", period))
    rate = tax_unit("aca_required_contribution_percentage", period)
    contribution = income * rate / MONTHS_IN_YEAR
    by_month = period.start.year >= 2027 and uses_coverage_month_credit(
        tax_unit, period
    )
    credits = {}
    for month, on_plan in covered.items():
        if (matches & on_plan).any():
            benchmark = tax_unit("aca_ptc_slcsp", month)
            available = max_(0, benchmark - contribution)
            if np.any(by_month):
                # Each month's award already stops at that month's premium.
                award = tax_unit("aca_ptc_before_filing_gate_by_month", month)
                available = where(by_month, award, available)
            credits[month] = where(on_plan, available, 0)
    return matches, credits
