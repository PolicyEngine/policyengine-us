from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.is_school_meal_categorically_eligible import (
    _school_meal_child_categorical_eligibility,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    SchoolMealTier,
    compute_school_meal_tier,
)


class is_approved_for_free_or_reduced_price_school_meals(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Approved for free or reduced-price school meals"
    documentation = (
        "Whether a member of the SPM unit is approved for free or "
        "reduced-price school meals, as programs such as the Affordable "
        "Connectivity Program require. The model uses receipt of free or "
        "reduced-price meal value as the proxy. The 2020-2022 federal "
        "pandemic waivers served free meals to all students without "
        "approving anyone, so while they are in effect, approval follows the "
        "tier the unit would have without them, or a schoolchild's own "
        "categorical eligibility."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t47/s1752/#a-6-B",
        "https://web.archive.org/web/20211217185818/https://www.fns.usda.gov/cn/covid-19-child-nutrition-response-85",
    )

    def formula(spm_unit, period, parameters):
        meal_value = add(
            spm_unit, period, ["free_school_meals", "reduced_price_school_meals"]
        )
        federal_waiver = spm_unit("federal_universal_free_school_meals", period)
        tier_without_waiver = compute_school_meal_tier(
            spm_unit, period, parameters, include_federal_waiver=False
        )
        in_school = spm_unit.members("is_in_k12_school", period)
        child_categorical = _school_meal_child_categorical_eligibility(
            spm_unit.members, period, parameters
        )
        approved_under_waiver = (
            spm_unit("takes_up_school_meals_if_eligible", period)
            & (spm_unit.sum(in_school) > 0)
            & (
                (tier_without_waiver != SchoolMealTier.PAID)
                | spm_unit.any(in_school & child_categorical)
            )
        )
        return where(federal_waiver, approved_under_waiver, meal_value > 0)
