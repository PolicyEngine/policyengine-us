from policyengine_core.enums import EnumArray
from policyengine_us.variables.gov.usda.school_meals.school_meal_fpg import (
    meal_input_mask,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.school_meal_categorical_eligibility_months import (
    covered_months,
)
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
from policyengine_us.variables.gov.usda.school_meals.state_has_universal_free_school_meals import (
    outside_state_school_meals,
)

# Supplied tiers, daily subsidies or paid daily subsidies fix the meal values
# without saying what the household's categorical eligibility changed, so
# they keep the year's values whatever the eligibility's months. So does a
# reform that changes one of these variables.
SUPPLIED_SCHOOL_MEAL_VALUES = (
    "school_meal_tier",
    "school_meal_breakfast_tier",
    "school_meal_lunch_tier",
    "school_meal_child_breakfast_tier",
    "school_meal_child_lunch_tier",
    "school_meal_daily_subsidy",
    "school_meal_paid_daily_subsidy",
)
# A supplied poverty guideline or ratio, or one a reform changes, names no
# school year, so it holds for the whole year.
SCHOOL_MEAL_GUIDELINES = ("spm_unit_fpg", "school_meal_fpg", "school_meal_fpg_ratio")
JANUARY_TO_JUNE = 6


def school_meal_values_reform_changed(system, period):
    """Whether a reform changes a meal tier, daily subsidy or paid daily
    subsidy in the period."""
    return any(
        reform_changed_variable(system, variable, period)
        for variable in SUPPLIED_SCHOOL_MEAL_VALUES
    )


def pupil_meal_tier(
    spm_unit,
    period,
    parameters,
    meal,
    child_tier,
    *,
    include_household_category=True,
    last_year_limits=False,
):
    """Replace only the universal component for excluded private pupils."""
    excluded = outside_state_school_meals(spm_unit.members, period, parameters)
    if not excluded.any():
        return child_tier

    overrides = (
        "school_meal_tier",
        "state_has_universal_free_school_meals",
        f"school_meal_{meal}_tier",
    )
    if meal == "breakfast":
        overrides += ("state_has_universal_free_school_breakfast",)
    system = spm_unit.simulation.tax_benefit_system
    for name in overrides:
        if reform_changed_variable(system, name, period):
            return child_tier
        excluded &= ~spm_unit.project(meal_input_mask(spm_unit, name, period))
    if not excluded.any():
        return child_tier

    tier = SchoolMealTier.encode(
        compute_school_meal_tier(
            spm_unit,
            period,
            parameters,
            include_household_category=include_household_category,
            last_year_limits=last_year_limits,
            include_state_universal=False,
        )
    )
    if meal == "breakfast":
        fallback = school_meal_breakfast_tier_from(
            spm_unit,
            period,
            parameters,
            tier,
            last_year_limits=last_year_limits,
            include_state_universal=False,
        )
    else:
        fallback = school_meal_lunch_tier_from(spm_unit, period, parameters, tier)
    indices = np.asarray(SchoolMealTier.encode(fallback))
    return where(excluded, spm_unit.project(indices), child_tier)


def _school_meal_tiers_without_household_category(
    spm_unit, period, parameters, last_year_limits=False
):
    """Return each meal's SPM-unit and member tiers, as strings, without the
    household's categorical eligibility. Each child's own categorical
    eligibility still gives that child free meals."""
    tier = SchoolMealTier.encode(
        compute_school_meal_tier(
            spm_unit,
            period,
            parameters,
            include_household_category=False,
            last_year_limits=last_year_limits,
        )
    )
    child_categorical = _school_meal_child_categorical_eligibility(
        spm_unit.members, period, parameters
    )
    meal_tiers = {
        "breakfast": school_meal_breakfast_tier_from(
            spm_unit, period, parameters, tier, last_year_limits
        ),
        "lunch": school_meal_lunch_tier_from(spm_unit, period, parameters, tier),
    }
    tiers = {}
    for meal, meal_tier in meal_tiers.items():
        meal_tier = SchoolMealTier.encode(meal_tier)
        child_tier = pupil_meal_tier(
            spm_unit,
            period,
            parameters,
            meal,
            spm_unit.project(np.asarray(meal_tier)),
            include_household_category=False,
            last_year_limits=last_year_limits,
        )
        child_tier = where(child_categorical, SchoolMealTier.FREE.index, child_tier)
        tiers[meal] = (
            meal_tier.decode_to_str(),
            EnumArray(child_tier, SchoolMealTier).decode_to_str(),
        )
    return tiers


def school_meal_daily_rate(
    spm_unit,
    period,
    parameters,
    *,
    net=False,
    tier=None,
    household_category=True,
    last_year_limits=False,
):
    """Average each school child's meal rates, optionally net of paid rates.

    With household_category=False, the household's categorical eligibility
    is left out of the tiers. Those tiers use last year's income limits with
    last_year_limits=True.
    """
    state_group = spm_unit.household("state_group_str", period)
    child_state_group = spm_unit.project(state_group)
    in_school = spm_unit.members("is_in_k12_school", period)
    children = spm_unit.sum(in_school)
    p_amount = parameters(period).gov.usda.school_meals.amount
    tiers = (
        None
        if household_category
        else _school_meal_tiers_without_household_category(
            spm_unit, period, parameters, last_year_limits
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
    eligibility, or when a caller supplied, or a reform changed, a meal tier,
    daily subsidy or paid daily subsidy. A changed variable returns None
    before the categorical eligibility, which reads SNAP, is calculated.
    """
    simulation = spm_unit.simulation
    if school_meal_values_reform_changed(simulation.tax_benefit_system, period):
        return None
    # A branch that supplies an input drops only the values calculated after
    # the input was first calculated or stored, and testing for an input
    # calculates nothing. So calculate the paid daily subsidy before testing
    # for it. The caller has calculated the tiers. Unless a reform changes a
    # meal value, the free meal formula calculates the daily subsidy first,
    # and the reduced-price formula reaches this only after calculating free
    # meals.
    spm_unit("school_meal_paid_daily_subsidy", period)
    if any(
        has_input_for_period(simulation, variable, period)
        for variable in SUPPLIED_SCHOOL_MEAL_VALUES
    ):
        return None
    category = spm_unit("meets_school_meal_categorical_eligibility", period)
    if not category.any():
        return None
    months, _ = covered_months(spm_unit, period, parameters)
    part_year = category & (months < MONTHS_IN_YEAR)
    if not part_year.any():
        return None
    return part_year, months / MONTHS_IN_YEAR


def _without_prior_approval(spm_unit, period):
    """Only an explicit negative answer rules out a continuing approval.

    The prior year's calculated proxy cannot distinguish an approval for the
    school year still in force from earlier receipt. Do not calculate it.
    """
    name = "is_approved_for_free_or_reduced_price_school_meals"
    prior = period.last_year
    entered = meal_input_mask(spm_unit, name, prior)
    if not entered.any():
        return entered
    return entered & ~spm_unit(name, prior)


def _share_before_reported_receipt(spm_unit, period):
    """Return the share of the year before the first month of reported SNAP or
    TANF, at most January through June.

    A determination that rests on the receipt lasts through June, even if the
    receipt ends earlier. Entered months, or an entered categorical eligibility
    of false, don't change this share.
    """
    months = np.full(spm_unit.count, JANUARY_TO_JUNE)
    for index, month in enumerate(period.get_subperiods(MONTH)[:JANUARY_TO_JUNE]):
        received = add(spm_unit, month, ["receives_snap", "receives_tanf"]) > 0
        months = where(received, min_(months, index), months)
    return months / MONTHS_IN_YEAR


def school_meal_last_year_limits_share(spm_unit, period, parameters):
    """Return the share of the year in which last year's income limits decide
    each SPM unit's tiers: January through June in the states where the limits
    change in July without prior approval, less any months that categorical
    eligibility covers.

    Returns None when no unit lives in such a state, or when a caller
    supplied, or a reform changed, the guideline, the ratio, a meal tier, the
    daily subsidy or the paid daily subsidy.
    """
    simulation = spm_unit.simulation
    system = simulation.tax_benefit_system
    p = parameters(period).gov.usda.school_meals
    changes_in_july = is_in(
        spm_unit.household("state_code_str", period),
        p.states_with_income_limits_from_july,
    )
    if not changes_in_july.any():
        return None
    changes_in_july &= _without_prior_approval(spm_unit, period)
    for name in SCHOOL_MEAL_GUIDELINES:
        changes_in_july &= ~meal_input_mask(spm_unit, name, period)
    if (
        not changes_in_july.any()
        or school_meal_values_reform_changed(system, period)
        or any(
            reform_changed_variable(system, variable, period)
            for variable in SCHOOL_MEAL_GUIDELINES
        )
        or any(
            has_input_for_period(simulation, variable, period)
            for variable in SUPPLIED_SCHOOL_MEAL_VALUES
        )
    ):
        return None
    category = spm_unit("meets_school_meal_categorical_eligibility", period)
    before_july = np.zeros(spm_unit.count)
    if category.any():
        # Months counted through December reach January to June last.
        _, through_december = covered_months(spm_unit, period, parameters)
        before_july = where(category, max_(through_december - JANUARY_TO_JUNE, 0), 0)
    return where(changes_in_july, JANUARY_TO_JUNE - before_july, 0) / MONTHS_IN_YEAR


def school_meal_annual_daily_rate(
    spm_unit, period, parameters, *, net=False, tier=None
):
    """Average each school child's meal rates over the year.

    Before the household's categorical eligibility starts, its children get
    the rates of the tiers they have without it. In the states where the
    income limits change in July, those tiers use last year's limits from
    January through June.
    """
    rate = school_meal_daily_rate(spm_unit, period, parameters, net=net, tier=tier)
    share = school_meal_household_category_share(spm_unit, period, parameters)
    last_year_share = school_meal_last_year_limits_share(spm_unit, period, parameters)
    if share is None and last_year_share is None:
        return rate
    rate_without_category = school_meal_daily_rate(
        spm_unit,
        period,
        parameters,
        net=net,
        tier=tier,
        household_category=False,
    )
    if share is not None:
        part_year, covered = share
        rate = where(
            part_year,
            rate_without_category + covered * (rate - rate_without_category),
            rate,
        )
    if last_year_share is not None:
        last_year_share = min_(
            last_year_share, _share_before_reported_receipt(spm_unit, period)
        )
        last_year_rate = school_meal_daily_rate(
            spm_unit,
            period,
            parameters,
            net=net,
            tier=tier,
            household_category=False,
            last_year_limits=True,
        )
        rate = rate - last_year_share * (rate_without_category - last_year_rate)
    return rate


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
        "the tiers without it. In the states that "
        "states_with_income_limits_from_july lists, January through June count "
        "at the previous limits only with an explicit false prior-year "
        "is_approved_for_free_or_reduced_price_school_meals input, and only "
        "before the first month of reported SNAP or TANF. Prior "
        "approval or an unknown answer retains the annual tiers, as does a "
        "supplied poverty guideline or ratio. "
        "Units without schoolchildren retain their "
        "common per-child rate and receive no annual school-meal value."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1773#e_1_A",
        "https://www.govinfo.gov/content/pkg/FR-2026-07-16/pdf/2026-14252.pdf#page=3",
        "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(c)(1)",
        # The income limits apply "during the 12-month period beginning July 1".
        "https://uscode.house.gov/us/usc/t42/s1758/#b-1-A",
        "https://www.govinfo.gov/content/pkg/FR-2026-04-09/pdf/2026-06842.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        return school_meal_annual_daily_rate(spm_unit, period, parameters)
