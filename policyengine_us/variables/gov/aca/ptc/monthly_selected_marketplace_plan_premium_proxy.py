from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.slspc.aca_ptc_slcsp import (
    benchmark_premium,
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
        "amounts after adjusting for common family Medicaid months and continues to accept supplied annual premiums. "
        "A pregnant person who keeps CHIP under the unborn child option "
        "(chip_enrolled) is not on the plan, so the premium is the share for "
        "the other enrollees, in proportion to benchmark premiums."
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
        # A pregnant woman who keeps the unborn child's CHIP (chip_enrolled:
        # her tax unit gets no credit or subsidy) is not on the plan that
        # another member buys at full price. The plan is priced for the other
        # enrollees, as their share of the benchmark premium. A supplied
        # pays_aca_premium already says who is charged, and CHIP categories
        # are not defined for 2014.
        keeps_unborn_child_chip = np.zeros(person.count, dtype=bool)
        if year.start.year > 2014 and not has_input_for_period(
            tax_unit.simulation, "pays_aca_premium", year
        ):
            chip_category = person("chip_category", year)
            keeps_unborn_child_chip = (
                (chip_category == chip_category.possible_values.PREGNANT_FCEP)
                & person("chip_enrolled", year)
                & person("pays_aca_premium", year)
            )
        if keeps_unborn_child_chip.any():
            enrolled = person("is_aca_marketplace_enrollee", year)
            whole_plan = benchmark_premium(
                tax_unit, period, parameters, enrolled, enrolled
            )
            other_enrollees = benchmark_premium(
                tax_unit, period, parameters, ~keeps_unborn_child_chip, enrolled
            )
            share = np.divide(
                other_enrollees,
                whole_plan,
                out=np.ones_like(whole_plan),
                where=whole_plan > 0,
            )
            selected_plan_premium = selected_plan_premium * share
        return where(
            enrolls & pays_marketplace_premium,
            selected_plan_premium
            * tax_unit("marketplace_share_of_year_outside_family_medicaid", year),
            0,
        )
