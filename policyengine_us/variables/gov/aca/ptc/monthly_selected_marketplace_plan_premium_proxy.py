from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.is_aca_marketplace_enrollee import (
    marketplace_members_after_expansion,
)
from policyengine_us.variables.gov.aca.slspc.is_aca_family_tier_dependent_child import (
    family_tier_child_condition_for_policy,
)
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_category import (
    family_tier_category,
)
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_multiplier import (
    family_tier_multiplier,
)


def remaining_plan_premium(tax_unit, period, parameters, enrolled):
    """Price the New York tier for the people still on the selected plan."""
    person = tax_unit.members
    year = period.this_year
    child = family_tier_child_condition_for_policy(person, period, parameters)
    tier = family_tier_category(tax_unit, period, parameters, enrolled, child)
    multiplier = family_tier_multiplier(
        tax_unit, period, parameters, tier, enrolled, child
    )

    def price(name):
        if has_input_for_period(tax_unit.simulation, name, period):
            return tax_unit(name, period)
        return tax_unit.household(name + "_age_0", period) * multiplier

    category = tax_unit("selected_marketplace_plan_category", year)
    premium = where(
        category == category.possible_values.BRONZE,
        price("lcbp"),
        price("slcsp") * tax_unit("selected_marketplace_plan_benchmark_ratio", year),
    )
    return where(tax_unit.any(enrolled), premium, 0)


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
        transition = marketplace_members_after_expansion(tax_unit, period, parameters)
        if transition is not None:
            affected, remaining = transition
            selected_plan_premium = where(
                affected & (share == 1),
                remaining_plan_premium(tax_unit, period, parameters, remaining),
                selected_plan_premium,
            )
        return where(
            enrolls & pays_marketplace_premium,
            selected_plan_premium * share,
            0,
        )
