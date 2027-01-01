from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.aca_marketplace_months_before_basic_health_program import (
    marketplace_window,
)


# Core uses the default to fill omitted rows in an input array.
MISSING_PLAN_PREMIUM = -1.0


def unconditional_monthly_selected_marketplace_plan_premium(tax_unit, period):
    """Return the monthly selected Marketplace plan premium before enrollment gating."""
    year = period.this_year
    category = tax_unit("selected_marketplace_plan_category", year)
    silver_premium = tax_unit("slcsp", period) * tax_unit(
        "selected_marketplace_plan_benchmark_ratio", year
    )
    return where(
        category == category.possible_values.BRONZE,
        tax_unit("lcbp", period),
        silver_premium,
    )


class monthly_selected_marketplace_plan_premium_proxy(Variable):
    value_type = float
    default_value = MISSING_PLAN_PREMIUM
    entity = TaxUnit
    label = "Monthly selected Marketplace plan premium proxy"
    unit = USD
    definition_period = MONTH
    documentation = (
        "The selected plan premium for one month, using that month's bronze "
        "or silver price. Plan selection, take-up and enrollment remain annual "
        "inputs. The annual selected_marketplace_plan_premium_proxy sums these "
        "amounts after adjusting for common family Medicaid months and continues to accept supplied annual premiums."
    )

    def formula(tax_unit, period, parameters):
        year = period.this_year
        person = tax_unit.members
        pays_marketplace_premium = tax_unit.any(person("pays_aca_premium", year))
        if not pays_marketplace_premium.any():
            return np.zeros(tax_unit.count, dtype=float)
        enrolls = tax_unit("enrolls_in_aca_marketplace", year)
        selected_plan_premium = unconditional_monthly_selected_marketplace_plan_premium(
            tax_unit, period
        )
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", year)
        window = marketplace_window(tax_unit, year)
        if window is not None:
            count, last = window
            month = period.start.month
            on_plan = (month > last - count) & (month <= last)
            share = where(count > 0, on_plan, share)
        return where(
            enrolls & pays_marketplace_premium,
            selected_plan_premium * share,
            0,
        )
