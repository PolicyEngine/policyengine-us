from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.wic.wic_category import wic_pregnancy_month
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def wic_economic_unit_size(spm_unit, period, infant_age_limit=None):
    person = spm_unit.members
    foster_child = person("ga_wic_foster_child", period)
    pregnancies = person("current_pregnancies", period.this_year)
    if infant_age_limit is not None:
        # A positive month supplies timing for this person's annual count.
        # A calendar of zeros alone leaves the annual fallback in place.
        has_months = np.zeros(person.count, dtype=bool)
        for month in period.this_year.get_subperiods(MONTH):
            has_months |= person("current_pregnancy_month", month) > 0
        active = wic_pregnancy_month(person, period)
        pregnancies = where(has_months & ~active, 0, pregnancies)
        # An infant already in the annual unit stands for the expected child.
        infant = person("age", period.this_year) < infant_age_limit
        counted = spm_unit.any(infant & ~person("is_in_foster_care", period))
        expected = (pregnancies == 0) & active
        pregnancies = pregnancies + (expected & ~spm_unit.project(counted))
    return max_(
        1,
        spm_unit("spm_unit_size", period.this_year)
        - spm_unit.sum(foster_child)
        + spm_unit.sum(pregnancies * ~foster_child),
    )


class wic_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "WIC income limit"
    documentation = "Annual income limit for WIC direct income eligibility"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1786#d_2_A_i",
        "https://www.law.cornell.edu/cfr/text/7/246.7#d_2_vii",
        "https://www.fns.usda.gov/wic/income-eligibility-guidelines-2025-26",
        # PDF pages 1-3.
        "https://www.govinfo.gov/content/pkg/FR-2016-03-18/pdf/2016-06222.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        infant_age_limit = parameters(period).gov.usda.wic.age_limit.infant
        wic_unit_size = wic_economic_unit_size(spm_unit, period, infant_age_limit)
        state_group = spm_unit.household("state_group_str", period.this_year)
        wic_state_group = np.where(
            np.isin(state_group, ("AK", "HI")),
            state_group,
            "CONTIGUOUS_US",
        )

        year = period.start.year
        month = period.start.month
        hhs_guideline_year = year if month >= 7 else year - 1
        annual_fpg = fpg(
            wic_unit_size,
            wic_state_group,
            f"{hhs_guideline_year}-01-01",
            parameters,
        )
        reduced_school_meal_limit = parameters(
            period
        ).gov.usda.school_meals.income.limit.REDUCED
        return np.ceil(annual_fpg * reduced_school_meal_limit)
