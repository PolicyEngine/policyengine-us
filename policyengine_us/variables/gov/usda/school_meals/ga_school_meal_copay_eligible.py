from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    SchoolMealTier,
)


class ga_school_meal_copay_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "SPM unit meets Georgia's school meal copay waiver date and income tests"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-245.3",
        "https://www.govinfo.gov/content/pkg/FR-2025-03-13/pdf/2025-03821.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        meals = parameters(period).gov.usda.school_meals
        if not meals.ga_reduced_price_copay_available:
            return np.zeros(spm_unit.count, dtype=bool)

        # The USDA school year in effect in January uses the prior year's
        # HHS guideline, with the current household size. Above eight people,
        # add USDA's separately rounded increment to the eight-person limit.
        size = spm_unit("spm_unit_size", period)
        guideline = fpg(min_(size, 8), "CONTIGUOUS_US", period, parameters, year_lag=1)
        prior_fpg = parameters(period.last_year).gov.hhs.fpg
        rate = meals.income.limit.REDUCED
        limit = np.ceil(np.round(rate * guideline, 6))
        increment = np.ceil(
            np.round(rate * prior_fpg.additional_person.CONTIGUOUS_US, 6)
        )
        income = spm_unit("school_meal_countable_income", period)
        state = spm_unit.household("state_code_str", period)
        return (state == "GA") & (income <= limit + increment * max_(size - 8, 0))


def ga_school_meal_copay_waived(person, period, tier, covered):
    reduced_and_covered = (tier == SchoolMealTier.REDUCED) & covered
    if not reduced_and_covered.any():
        return reduced_and_covered
    return reduced_and_covered & person.spm_unit(
        "ga_school_meal_copay_eligible", period
    )
