from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.is_school_meal_categorically_eligible import (
    _school_meal_child_categorical_eligibility,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_categorical_eligibility_months import (
    has_annual_school_meal_input,
)


def school_meal_daily_rate(spm_unit, period, parameters, *, net=False, tier=None):
    """Average each school child's meal rates, optionally net of paid rates."""
    state_group = spm_unit.household("state_group_str", period)
    child_state_group = spm_unit.project(state_group)
    in_school = spm_unit.members("is_in_k12_school", period)
    children = spm_unit.sum(in_school)
    p_amount = parameters(period).gov.usda.school_meals.amount
    meals = (("breakfast", "sbp"), ("lunch", "nslp"))
    has_common_input = has_annual_school_meal_input(
        spm_unit, "school_meal_tier", period
    )
    meals_to_weight = {
        meal
        for meal, _ in meals
        if not has_common_input
        and not has_annual_school_meal_input(
            spm_unit, f"school_meal_{meal}_tier", period
        )
    }
    if meals_to_weight:
        months = spm_unit("school_meal_categorical_eligibility_months", period)
        share_before = where(months > 0, 1 - months / MONTHS_IN_YEAR, 0)
        if share_before.any():
            child_share_before = where(
                _school_meal_child_categorical_eligibility(
                    spm_unit.members, period, parameters
                ),
                0,
                spm_unit.project(share_before),
            )
        else:
            meals_to_weight.clear()

    result = 0
    for meal, program in meals:
        rates = p_amount[program]
        common_tier = spm_unit(f"school_meal_{meal}_tier", period).decode_to_str()
        child_tier = spm_unit.members(
            f"school_meal_child_{meal}_tier", period
        ).decode_to_str()
        common_rate = rates[state_group][common_tier]
        child_rate = rates[child_state_group][child_tier]
        if net:
            common_rate = common_rate - rates[state_group]["PAID"]
            child_rate = child_rate - rates[child_state_group]["PAID"]
        if tier is not None:
            common_rate = where(common_tier == tier, common_rate, 0)
            child_rate = where(child_tier == tier, child_rate, 0)
        if meal in meals_to_weight:
            before_tier = spm_unit(
                f"school_meal_{meal}_tier_without_categorical_eligibility", period
            ).decode_to_str()
            before_rate = rates[state_group][before_tier]
            if net:
                before_rate = before_rate - rates[state_group]["PAID"]
            if tier is not None:
                before_rate = where(before_tier == tier, before_rate, 0)
            common_rate = common_rate + share_before * (before_rate - common_rate)
            if not has_annual_school_meal_input(
                spm_unit, f"school_meal_child_{meal}_tier", period
            ):
                child_rate = child_rate + child_share_before * (
                    spm_unit.project(before_rate) - child_rate
                )
        # Preserve the common per-child rate for units without schoolchildren;
        # their annual benefit remains zero. Inputs can still override it.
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
        "own categorical eligibility use the tiers without it. The model "
        "uses January reimbursement rates and spreads days evenly over "
        "the months of the year."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1773#e_1_A",
        "https://www.govinfo.gov/content/pkg/FR-2026-07-16/pdf/2026-14252.pdf#page=3",
        "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(c)(1)",
    )

    def formula(spm_unit, period, parameters):
        return school_meal_daily_rate(spm_unit, period, parameters)
