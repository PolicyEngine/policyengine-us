from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.is_school_meal_categorically_eligible import (
    _school_meal_child_categorical_eligibility,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_categorical_eligibility_months import (
    has_annual_school_meal_input,
)


_MEALS = (("breakfast", "sbp"), ("lunch", "nslp"))


def _months_before_certification(spm_unit, period):
    """Find meals whose tiers can change when the household is certified."""
    if has_annual_school_meal_input(spm_unit, "school_meal_tier", period):
        return {}
    meals = [
        meal
        for meal, _ in _MEALS
        if not has_annual_school_meal_input(
            spm_unit, f"school_meal_{meal}_tier", period
        )
    ]
    if not meals:
        return {}
    months = spm_unit("school_meal_categorical_eligibility_months", period)
    months = min_(months, MONTHS_IN_YEAR)
    months_before = where(months > 0, MONTHS_IN_YEAR - months, 0)
    if not months_before.any():
        return {}
    return dict.fromkeys(meals, months_before)


def _reimbursement_periods(period, months_before):
    """Return the rate date, share of the year and share before certification."""
    if months_before is None:
        return ((period.start, 1, None),)

    half_year = MONTHS_IN_YEAR // 2
    july = period.get_subperiods(MONTH)[half_year].start
    july_share = where(months_before != 0, 0.5, 0)
    return (
        (period.start, 1 - july_share, min_(months_before, half_year) / MONTHS_IN_YEAR),
        (july, july_share, max_(months_before - half_year, 0) / MONTHS_IN_YEAR),
    )


def school_meal_paid_rate_adjustment(spm_unit, period, parameters):
    """Adjust the January paid baseline for meals with part-year certification."""
    months_before_by_meal = _months_before_certification(spm_unit, period)
    if not months_before_by_meal:
        return 0

    state_group = spm_unit.household("state_group_str", period)
    adjustment = 0
    for meal, program in _MEALS:
        months_before = months_before_by_meal.get(meal)
        if months_before is not None:
            (january, _, _), (july, july_share, _) = _reimbursement_periods(
                period, months_before
            )
            january_rate = parameters(january).gov.usda.school_meals.amount[program]
            july_rate = parameters(july).gov.usda.school_meals.amount[program]
            adjustment = adjustment + july_share * (
                july_rate[state_group]["PAID"] - january_rate[state_group]["PAID"]
            )
    return adjustment


def _rate_for_tier(rates, meal_tier, net, tier):
    rate = rates[meal_tier]
    if net:
        rate = rate - rates["PAID"]
    if tier is not None:
        rate = where(meal_tier == tier, rate, 0)
    return rate


def school_meal_daily_rate(spm_unit, period, parameters, *, net=False, tier=None):
    """Average each school child's meal rates, optionally net of paid rates."""
    state_group = spm_unit.household("state_group_str", period)
    child_state_group = spm_unit.project(state_group)
    in_school = spm_unit.members("is_in_k12_school", period)
    children = spm_unit.sum(in_school)
    months_before_by_meal = _months_before_certification(spm_unit, period)
    if months_before_by_meal:
        child_tier_can_change = ~_school_meal_child_categorical_eligibility(
            spm_unit.members, period, parameters
        )

    result = 0
    for meal, program in _MEALS:
        common_tier = spm_unit(f"school_meal_{meal}_tier", period).decode_to_str()
        child_tier = spm_unit.members(
            f"school_meal_child_{meal}_tier", period
        ).decode_to_str()
        months_before = months_before_by_meal.get(meal)
        if months_before is not None:
            before_tier = spm_unit(
                f"school_meal_{meal}_tier_without_categorical_eligibility", period
            ).decode_to_str()
            child_tier_is_input = has_annual_school_meal_input(
                spm_unit, f"school_meal_child_{meal}_tier", period
            )

        for date, share, share_before in _reimbursement_periods(period, months_before):
            rates = parameters(date).gov.usda.school_meals.amount[program]
            common_rate = _rate_for_tier(rates[state_group], common_tier, net, tier)
            child_rate = _rate_for_tier(rates[child_state_group], child_tier, net, tier)
            if share_before is not None:
                before_rate = _rate_for_tier(rates[state_group], before_tier, net, tier)
                if not child_tier_is_input:
                    child_share_before = (
                        spm_unit.project(share_before) * child_tier_can_change
                    )
                    child_rate = spm_unit.project(
                        share
                    ) * child_rate + child_share_before * (
                        spm_unit.project(before_rate) - child_rate
                    )
                else:
                    child_rate = spm_unit.project(share) * child_rate
                common_rate = share * common_rate + share_before * (
                    before_rate - common_rate
                )
            # Units without schoolchildren retain their common daily rate.
            result = result + np.divide(
                spm_unit.sum(where(in_school, child_rate, 0)),
                children,
                out=common_rate.copy(),
                where=children > 0,
            )
    return result


class school_meal_daily_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "School meal subsidies per child per day"
    unit = USD
    documentation = (
        "Average subsidy per K-12 child per day, using each child's breakfast "
        "and lunch tiers. Units without schoolchildren retain their common "
        "per-child rate and receive no annual school-meal value. Before "
        "household categorical eligibility starts, students without their "
        "own categorical eligibility use the tiers without it. For part-year "
        "household certification, the model uses the January and July "
        "reimbursement schedules and spreads school days evenly across "
        "months. Annual tiers use January rates."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1773#e_1_A",
        "https://www.govinfo.gov/content/pkg/FR-2026-07-16/pdf/2026-14252.pdf#page=3",
        "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(c)(1)",
    )

    def formula(spm_unit, period, parameters):
        return school_meal_daily_rate(spm_unit, period, parameters)
