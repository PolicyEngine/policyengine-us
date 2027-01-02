from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    monthly_values,
    used_coverage_month_credit,
)
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium import (
    coverage_family_selected_plan_premium,
)
from policyengine_us.variables.gov.aca.ptc.aca_ptc_for_marketplace_months import (
    matched_monthly_credits,
)


def entered_prices(tax_unit, months, name):
    # Input presence is shared across units. Keep omitted rows and months
    # distinct from a supplied zero without calculating missing quotes.
    return np.stack(
        [
            tax_unit(name, month)
            if has_input_for_period(tax_unit.simulation, name, month)
            else np.full(tax_unit.count, -1.0)
            for month in months
        ]
    )


def dated_premium_cap(tax_unit, period, fallback, premium, share):
    sim = tax_unit.simulation
    months = period.get_subperiods(MONTH)
    family = "monthly_enrolled_coverage_family_premium"
    yearly = "selected_marketplace_plan_premium_proxy"
    annual_entered = has_input_for_period(sim, yearly, period)
    bronze_quotes = all(has_input_for_period(sim, "lcbp", m) for m in months)
    if (
        not annual_entered
        and not bronze_quotes
        and not all(has_input_for_period(sim, family, m) for m in months)
    ):
        return fallback
    selected = entered_prices(
        tax_unit, months, "monthly_selected_marketplace_plan_premium_proxy"
    )
    no_price = (selected < 0).all(axis=0)
    limits = entered_prices(tax_unit, months, family)
    if bronze_quotes:
        category = tax_unit("selected_marketplace_plan_category", period)
        quotes = monthly_values(tax_unit, months, "lcbp")
        # Quotes price the entire policy. Keep the allocated annual cap for
        # a policy shared with enrollees outside the coverage family.
        use_quotes = (
            (category == category.possible_values.BRONZE)
            & (limits < 0).all(axis=0)
            & (premium == quotes.sum(axis=0))
        )
        limits = where(use_quotes, quotes, limits)
    if annual_entered:
        annual = tax_unit(yearly, period)
        no_price &= annual < 0
        # Only the full policy premium identifies the missing price.
        # An allocated family share can differ from month to month.
        missing = selected == -1
        balance = annual - max_(0, selected).sum(axis=0, dtype=np.float64)
        infer = (
            (missing.sum(axis=0) == 1)
            & (selected >= -1).all(axis=0)
            & (balance >= 0)
            & (premium == annual)
        )
        limits = where(infer, where(missing, balance, selected), limits)
    else:
        infer = False
    eligible = (share == 1) & (fallback > 0) & (no_price | infer)
    eligible &= (limits >= 0).all(axis=0)
    if not eligible.any():
        return fallback
    benchmark = monthly_values(tax_unit, months, "aca_ptc_slcsp")
    use = eligible & (np.ptp(benchmark, axis=0) > 0)
    income = max_(0, tax_unit("aca_magi", period))
    rate = tax_unit("aca_required_contribution_percentage", period)
    available = max_(0, benchmark - income * rate / MONTHS_IN_YEAR)
    used = min_(available, limits).sum(axis=0, dtype=np.float64)
    return where(use, used, fallback)


def used_credit_for_marketplace_months(
    tax_unit, period, parameters, annual_minimum=None
):
    """Apply the enrollment premium cap after assignment, once per plan month."""
    available = tax_unit("aca_ptc_for_marketplace_months", period)
    # The credit cannot exceed the enrollment premiums of the coverage
    # family (26 CFR 1.36B-3(d)(1)(i)); an enrollee outside the tax family
    # pays their own share of the policy.
    premium = max_(0, tax_unit("aca_ptc_coverage_family_premium", period))
    minimum = 0
    if annual_minimum is not None:
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        premium = max_(0, premium - annual_minimum * share)
        minimum = annual_minimum / MONTHS_IN_YEAR
    fallback = min_(available, premium)
    sim = tax_unit.simulation
    if has_input_for_period(sim, "aca_ptc_for_marketplace_months", period):
        return fallback

    if has_input_for_period(sim, "aca_ptc_coverage_family_premium", period):
        # A matching total confirms that the entered prices already cover
        # just this family. Otherwise the annual amount has no dated split.
        name = "monthly_selected_marketplace_plan_premium_proxy"
        months = period.get_subperiods(MONTH)
        if (
            annual_minimum is not None
            or has_input_for_period(sim, "aca_ptc", period)
            or not all(has_input_for_period(sim, name, m) for m in months)
        ):
            return fallback
        prices = monthly_values(tax_unit, months, name)
        total = prices.sum(axis=0, dtype=np.float64)
        consistent = (prices >= 0).all(axis=0) & (np.abs(total - premium) <= 0.01)
        if not consistent.any():
            return fallback
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        matches, credits = matched_monthly_credits(
            tax_unit, period, tax_unit("aca_ptc", period), share, cap_by_month=True
        )
        used = np.zeros(tax_unit.count)
        for month, credit in credits.items():
            used += min_(credit, tax_unit(name, month))
        return where(consistent & matches, used, fallback)

    share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
    if annual_minimum is None and not has_input_for_period(
        tax_unit.simulation, "aca_ptc", period
    ):
        fallback = dated_premium_cap(tax_unit, period, fallback, premium, share)
    matches, credits = matched_monthly_credits(
        tax_unit,
        period,
        tax_unit("aca_ptc", period),
        share,
        cap_by_month=annual_minimum is None,
    )
    if not credits:
        return fallback
    premiums = coverage_family_selected_plan_premium(
        tax_unit, period, parameters, monthly=True
    )
    used = np.zeros(tax_unit.count)
    for month, credit in credits.items():
        used += min_(credit, max_(0, premiums[month] - minimum))
    return where(matches, used, fallback)


class used_aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Used ACA premium tax credit for Marketplace months"
    documentation = (
        "Matching part-year family Medicaid counts reduce the credit to the remaining months. "
        "California from 2027 sums monthly credits capped by the family's "
        "premium. A negative price means missing and permits an estimate. "
        "Zero is a free month. Stored non-enrollment excludes estimated "
        "prices but allows supplied premiums. Elsewhere, "
        "use entered plan months matching the months left after family "
        "Medicaid, including a paid subset identified by dated benchmarks "
        "and complete prices. Without family Medicaid use twelve known plan "
        "prices with at least one payment. For varying benchmarks also use "
        "a single price implied by the annual total, or complete family "
        "premiums or bronze quotes when plan prices are absent. "
        "Sum the lesser of each month's "
        "coverage-family premium and "
        "benchmark less one twelfth of the required contribution, floored at zero "
        "(26 USC 36B(b)(1)-(2), 26 CFR 1.36B-3(d)(1)). Otherwise, or if the "
        "year's aca_ptc or aca_ptc_for_marketplace_months is supplied, "
        "or an entered family total lacks matching monthly prices, "
        "cap the available credit at the annual family premium "
        "(aca_ptc_coverage_family_premium), where a missing premium counts as zero. "
        "The calculated "
        "selected premium is zero without modeled Marketplace enrollment. "
        "A supplied enrollment premium can still apply. Household net income "
        "and household tax count this credit through premium_tax_credit_in_force. "
        "Sum used_aca_ptc across tax units for total credits received and "
        "their federal cost."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)(1)"

    def formula(tax_unit, period, parameters):
        return used_credit_for_marketplace_months(tax_unit, period, parameters)

    def formula_2027(tax_unit, period, parameters):
        return used_coverage_month_credit(
            tax_unit, period, parameters, used_credit_for_marketplace_months
        )
