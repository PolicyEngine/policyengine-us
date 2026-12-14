from policyengine_core.enums import EnumArray
from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.is_school_meal_categorically_eligible import (
    _school_meal_child_categorical_eligibility,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_breakfast_tier import (
    school_meal_breakfast_tier_from,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_lunch_tier import (
    school_meal_lunch_tier_from,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    SchoolMealTier,
    compute_school_meal_tier,
)

# Supplied tiers, daily subsidies or paid daily subsidies fix the meal values
# without saying what the household's categorical eligibility changed, so
# they keep the year's values whatever the eligibility's months. So does a
# reform that neutralizes one of these variables.
SUPPLIED_SCHOOL_MEAL_VALUES = (
    "school_meal_tier",
    "school_meal_breakfast_tier",
    "school_meal_lunch_tier",
    "school_meal_child_breakfast_tier",
    "school_meal_child_lunch_tier",
    "school_meal_daily_subsidy",
    "school_meal_paid_daily_subsidy",
)


def _school_meal_rule_tiers(spm_unit, period, parameters, *, household_category):
    """Return each meal's SPM-unit and member tiers, as strings, from the
    model's own tier rules, with or without the household's categorical
    eligibility. Each child's own categorical eligibility still gives that
    child free meals."""
    tier = SchoolMealTier.encode(
        compute_school_meal_tier(
            spm_unit,
            period,
            parameters,
            include_household_category=household_category,
        )
    )
    child_categorical = _school_meal_child_categorical_eligibility(
        spm_unit.members, period, parameters
    )
    tiers = {}
    for meal, tier_from in (
        ("breakfast", school_meal_breakfast_tier_from),
        ("lunch", school_meal_lunch_tier_from),
    ):
        meal_tier = SchoolMealTier.encode(tier_from(spm_unit, period, parameters, tier))
        child_tier = where(
            child_categorical,
            SchoolMealTier.FREE.index,
            spm_unit.project(np.asarray(meal_tier)),
        )
        tiers[meal] = (
            meal_tier.decode_to_str(),
            EnumArray(child_tier, SchoolMealTier).decode_to_str(),
        )
    return tiers


def _school_meal_tiers_follow_rules(spm_unit, period, parameters):
    """Return the SPM units whose tier variables give what the model's own
    tier rules give.

    A reform that replaces a tier formula can give other tiers. The rules
    then cannot say what the tiers would be without the household's
    categorical eligibility, so those units keep the full-year values.
    """
    rules = _school_meal_rule_tiers(
        spm_unit, period, parameters, household_category=True
    )
    follow = np.ones(spm_unit.count, dtype=bool)
    for meal, (common_rule, child_rule) in rules.items():
        common = spm_unit(f"school_meal_{meal}_tier", period).decode_to_str()
        child = spm_unit.members(
            f"school_meal_child_{meal}_tier", period
        ).decode_to_str()
        follow = follow & (common == common_rule) & spm_unit.all(child == child_rule)
    return follow


def school_meal_daily_rate(
    spm_unit, period, parameters, *, net=False, tier=None, household_category=True
):
    """Average each school child's meal rates, optionally net of paid rates.

    With household_category=False, the household's categorical eligibility
    is left out of the tiers.
    """
    state_group = spm_unit.household("state_group_str", period)
    child_state_group = spm_unit.project(state_group)
    in_school = spm_unit.members("is_in_k12_school", period)
    children = spm_unit.sum(in_school)
    p_amount = parameters(period).gov.usda.school_meals.amount
    tiers = (
        None
        if household_category
        else _school_meal_rule_tiers(
            spm_unit, period, parameters, household_category=False
        )
    )
    result = 0
    for meal, program in (("breakfast", "sbp"), ("lunch", "nslp")):
        rates = p_amount[program]
        if household_category:
            common_tier = spm_unit(f"school_meal_{meal}_tier", period).decode_to_str()
            child_tier = spm_unit.members(
                f"school_meal_child_{meal}_tier", period
            ).decode_to_str()
        else:
            common_tier, child_tier = tiers[meal]
        common_rate = rates[state_group][common_tier]
        child_rate = rates[child_state_group][child_tier]
        if net:
            common_rate = common_rate - rates[state_group]["PAID"]
            child_rate = child_rate - rates[child_state_group]["PAID"]
        if tier is not None:
            common_rate = where(common_tier == tier, common_rate, 0)
            child_rate = where(child_tier == tier, child_rate, 0)
        # Preserve the common per-child rate for units without schoolchildren;
        # their annual benefit remains zero. Inputs can still override it.
        result = result + np.divide(
            spm_unit.sum(where(in_school, child_rate, 0)),
            children,
            out=common_rate.copy(),
            where=children > 0,
        )
    return result


def school_meal_household_category_share(spm_unit, period, parameters):
    """Return the SPM units whose household categorical eligibility covers
    part of the year, and the share of the year it covers.

    Returns None when no unit has part-year household categorical
    eligibility, or when a caller supplied, or a reform neutralized, a meal
    tier, daily subsidy or paid daily subsidy. Units whose tiers differ from
    the model's own tier rules keep the full year.
    """
    simulation = spm_unit.simulation
    system = simulation.tax_benefit_system
    if any(
        system.get_variable(variable).is_neutralized
        for variable in SUPPLIED_SCHOOL_MEAL_VALUES
    ):
        return None
    # A branch that supplies an input drops only the values calculated after
    # the input was first calculated or stored, and testing for an input
    # calculates nothing. So calculate the paid daily subsidy before testing
    # for it. The caller has calculated the tiers, and the free and
    # reduced-price formulas calculate the daily subsidy.
    spm_unit("school_meal_paid_daily_subsidy", period)
    if any(
        has_input_for_period(simulation, variable, period)
        for variable in SUPPLIED_SCHOOL_MEAL_VALUES
    ):
        return None
    category = spm_unit("meets_school_meal_categorical_eligibility", period)
    if not category.any():
        return None
    months = spm_unit("school_meal_categorical_eligibility_months", period)
    part_year = category & (months < MONTHS_IN_YEAR)
    if not part_year.any():
        return None
    part_year = part_year & _school_meal_tiers_follow_rules(
        spm_unit, period, parameters
    )
    if not part_year.any():
        return None
    return part_year, np.clip(months, 0, MONTHS_IN_YEAR) / MONTHS_IN_YEAR


def school_meal_annual_daily_rate(
    spm_unit, period, parameters, *, net=False, tier=None
):
    """Average each school child's meal rates over the year.

    Before the household's categorical eligibility starts, its children get
    the rates of the tiers they have without it.
    """
    rate = school_meal_daily_rate(spm_unit, period, parameters, net=net, tier=tier)
    share = school_meal_household_category_share(spm_unit, period, parameters)
    if share is None:
        return rate
    part_year, covered = share
    rate_without_category = school_meal_daily_rate(
        spm_unit,
        period,
        parameters,
        net=net,
        tier=tier,
        household_category=False,
    )
    return where(
        part_year,
        rate_without_category + covered * (rate - rate_without_category),
        rate,
    )


class school_meal_daily_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "School meal subsidies per child per day"
    unit = USD
    documentation = (
        "Average subsidy per K-12 child per day over the year, using each "
        "child's breakfast and lunch tiers. When the household's categorical "
        "eligibility covers part of the year, the months before it count at "
        "the tiers without it. Units without schoolchildren retain their "
        "common per-child rate and receive no annual school-meal value."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1773#e_1_A",
        "https://www.govinfo.gov/content/pkg/FR-2026-07-16/pdf/2026-14252.pdf#page=3",
        "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(c)(1)",
    )

    def formula(spm_unit, period, parameters):
        return school_meal_annual_daily_rate(spm_unit, period, parameters)
