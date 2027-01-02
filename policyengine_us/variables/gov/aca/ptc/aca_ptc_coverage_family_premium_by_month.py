from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium import (
    coverage_family_share,
)
from policyengine_us.variables.gov.aca.ptc.monthly_selected_marketplace_plan_premium_proxy import (
    unconditional_monthly_selected_marketplace_plan_premium,
)
from policyengine_us.variables.gov.aca.eligibility.is_aca_coverage_family_member import (
    in_ptc_coverage_family,
)


def premium_input(tax_unit, name, period):
    # The selected-plan formulas read enrollment, which reads assigned credit.
    if has_input_for_period(tax_unit.simulation, name, period):
        return tax_unit(name, period)
    return tax_unit.filled_array(-1.0)


def priced_month_share(prices, months_outside):
    return min_(1, months_outside / max_(1, (prices > 0).sum(axis=0)))


def distribute_premium(annual, supplied, estimates, months_outside):
    """Keep entered months fixed and divide the annual balance by relative price."""
    fixed = supplied >= 0
    prices = where(fixed, supplied, estimates)
    if (annual < 0).all():
        return prices
    weights = where(fixed, 0, estimates)
    weights = where(weights.sum(axis=0) > 0, weights, ~fixed)
    # A reported annual total already excludes months of family Medicaid.
    # Count even the equal-weight fallback months when they receive a price.
    fixed_total = where(fixed, supplied, 0).sum(axis=0)
    paid = priced_month_share(where(fixed, supplied, weights), months_outside)
    balance = max_(0, annual / paid - fixed_total)
    total = weights.sum(axis=0)
    allocated = np.divide(
        weights * balance,
        total,
        out=np.zeros_like(prices, dtype=float),
        where=total > 0,
    )
    return where(fixed | (annual < 0), prices, allocated)


def marketplace_prices(tax_unit, year, parameters, months):
    """Return whole-policy and family prices before the Medicaid adjustment."""
    person = tax_unit.members
    pays = tax_unit.any(person("pays_aca_premium", year))
    category = tax_unit("selected_marketplace_plan_category", year)
    free_silver = (category == category.possible_values.SILVER) & (
        tax_unit("selected_marketplace_plan_benchmark_ratio", year) == 0
    )
    benchmarks = np.stack([tax_unit("aca_ptc_slcsp", month) for month in months])
    modeled = np.stack(
        [
            unconditional_monthly_selected_marketplace_plan_premium(tax_unit, month)
            for month in months
        ]
    )
    # A supplied bronze quote, like a zero silver ratio, can be free.
    bronze = category == category.possible_values.BRONZE
    quoted_bronze = (
        bronze
        & np.array(
            [
                has_input_for_period(tax_unit.simulation, "lcbp", month)
                for month in months
            ]
        )[:, None]
    )
    known = (modeled > 0) | free_silver | (quoted_bronze & (modeled == 0))
    estimates = where(pays & known, modeled, benchmarks)
    annual_plan = premium_input(
        tax_unit, "selected_marketplace_plan_premium_proxy", year
    )
    monthly_plan = np.stack(
        [
            premium_input(
                tax_unit, "monthly_selected_marketplace_plan_premium_proxy", month
            )
            for month in months
        ]
    )
    months_outside = max_(
        1,
        MONTHS_IN_YEAR
        * tax_unit("marketplace_share_of_year_outside_family_medicaid", year),
    )
    member = in_ptc_coverage_family(person, year)
    shared = tax_unit.filled_array(False)
    family_share = 1
    if not member.all():
        enrolled = person("is_aca_marketplace_enrollee", year)
        shared = tax_unit.any(enrolled & ~member)
        if shared.any():
            shares = np.stack(
                [
                    coverage_family_share(
                        tax_unit,
                        month,
                        parameters,
                        member,
                        enrolled,
                        monthly_quote=True,
                    )
                    for month in months
                ]
            )
            family_share = where(shared, shares, 1)
    annual_family = premium_input(tax_unit, "aca_ptc_coverage_family_premium", year)
    monthly_family = np.stack(
        [
            premium_input(tax_unit, "monthly_enrolled_coverage_family_premium", month)
            for month in months
        ]
    )
    # On an unshared plan a family zero also dates the annual plan balance.
    # Never replace a quoted plan price, including an explicit zero.
    uncovered = (
        (annual_plan >= 0) & ~shared & (monthly_family == 0) & (monthly_plan < 0)
    )
    plan = distribute_premium(
        annual_plan,
        where(uncovered, 0, monthly_plan),
        where(benchmarks > 0, estimates, 0),
        months_outside,
    )
    # Enrollees outside the credit family can still pay a whole-policy price.
    whole_policy = where((annual_plan < 0) & (monthly_plan < 0), estimates, plan)
    family = distribute_premium(
        annual_family, monthly_family, plan * family_share, months_outside
    )
    return (
        whole_policy,
        family,
        shared,
        (annual_plan >= 0) | (monthly_plan >= 0),
        months_outside,
    )


class aca_ptc_coverage_family_premium_by_month(Variable):
    value_type = float
    entity = TaxUnit
    label = "Marketplace premium for the coverage family by month"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)(1)(i)"
    )
    documentation = (
        "Entered monthly family premiums, including zero, take precedence. "
        "A negative price means missing. Spread each annual balance over "
        "unquoted months by plan price, using benchmark shares for a shared "
        "policy. The annual total excludes reported family Medicaid months."
    )

    def formula(tax_unit, period, parameters):
        year = period.this_year
        # Only annual inputs need prices from other months.
        annual = any(
            has_input_for_period(tax_unit.simulation, name, year)
            for name in (
                "selected_marketplace_plan_premium_proxy",
                "aca_ptc_coverage_family_premium",
            )
        )
        months = year.get_subperiods(MONTH) if annual else [period]
        _, family, _, _, _ = marketplace_prices(tax_unit, year, parameters, months)
        return family[months.index(period)]
