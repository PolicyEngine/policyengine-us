from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    whole_dollar_ratio_limit,
)


class tx_lifeline_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Texas Lifeline supplement"
    documentation = (
        "Whether the household qualifies for Lifeline under the Texas rule: "
        "through the federal test, with the Texas income limit, or through a "
        "program that only the Texas list has, such as CHIP. The model has no "
        "input for whether a household takes up energy aid, so an eligible "
        "household with energy costs counts as receiving it."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    # 16 TAC § 26.412(d)(1)-(2)
    reference = "https://www.puc.texas.gov/agency/rulesnlaws/subrules/telecom/26.412/26.412.pdf#page=2"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        texas_program = any_month(
            spm_unit, period, p.states.tx.uct.lifeline.categorical_eligibility
        )
        # The Texas list also has the "National School Lunch Program -- Free
        # Lunch Program". free_school_meals holds two other kinds of free meals:
        # those of the pandemic waivers, which approved no child for free lunch,
        # and reduced-price meals whose charge Texas pays. Leave both out.
        person = spm_unit.members
        category = spm_unit.any(
            person("is_in_k12_school", period)
            & person("is_school_meal_categorically_eligible", period)
        )
        ratio = spm_unit("school_meal_fpg_ratio", period)
        fpg = spm_unit("school_meal_fpg", period)
        limit = p.usda.school_meals.income.limit
        reduced_price_income = (
            ratio > whole_dollar_ratio_limit(limit.FREE, fpg, ratio.dtype)
        ) & (ratio <= whole_dollar_ratio_limit(limit.REDUCED, fpg, ratio.dtype))
        free_lunch = (
            (spm_unit("free_school_meals", period) > 0)
            & spm_unit("is_approved_for_free_or_reduced_price_school_meals", period)
            & (category | ~reduced_price_income)
        )
        return spm_unit("is_lifeline_eligible", period) | texas_program | free_lunch
