from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)
from policyengine_us.variables.gov.usda.wic._countable_income import wic_income_parts


def unemployed_adult(person, period, wages, benefits):
    """Look both ways for unemployment pay within this spell without wages."""
    year = period.this_year
    eligible = wages & benefits & person("is_adult", year)
    eligible &= person("monthly_employment_income", period) == 0
    unemployed = eligible & (person("monthly_unemployment_compensation", period) > 0)
    months = year.get_subperiods(MONTH)
    index = period.start.month - 1
    for direction in (reversed(months[:index]), months[index + 1 :]):
        searching = eligible & ~unemployed
        for month in direction:
            if not np.any(searching):
                break
            searching &= person("monthly_employment_income", month) == 0
            unemployed |= searching & (
                person("monthly_unemployment_compensation", month) > 0
            )
            searching &= ~unemployed
    return unemployed


class meets_wic_income_test(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    documentation = (
        "Meets the WIC income test. Complete monthly_employment_income and "
        "monthly_unemployment_compensation entries identify a layoff for "
        "the current income test."
    )
    label = "Meets WIC income test"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1786#d_2_A_i",
        "https://www.law.cornell.edu/cfr/text/7/246.7",
    )

    def formula(spm_unit, period, parameters):
        income = spm_unit("wic_countable_income", period.this_year)
        foster_child = spm_unit.members("ga_wic_foster_child", period)
        if np.any(foster_child):
            # The annual SPM-unit total includes foster children's earnings
            # and benefits. Remove their own income only in placement months.
            personal, _ = wic_income_parts(spm_unit, period.this_year, parameters)
            income = income - spm_unit.sum(foster_child * personal)
        limit = spm_unit("wic_income_limit", period.first_month)
        annual_pass = income <= limit
        year = period.this_year
        person = spm_unit.members
        wages = entered_pay(person, year, "monthly_employment_income")
        benefits = entered_pay(person, year, "monthly_unemployment_compensation")
        if not np.any(wages & benefits):
            return annual_pass

        unemployed = spm_unit.any(unemployed_adult(person, period, wages, benefits))
        if not np.any(unemployed):
            return annual_pass

        # Each complete series replaces just its own annual amount.
        current = np.asarray(income, dtype=np.float64)
        for entered, monthly_name, annual_name in (
            (wages, "monthly_employment_income", "employment_income"),
            (
                benefits,
                "monthly_unemployment_compensation",
                "total_unemployment_compensation",
            ),
        ):
            monthly = np.asarray(person(monthly_name, period), dtype=np.float64)
            annual = np.asarray(person(annual_name, year), dtype=np.float64)
            change = MONTHS_IN_YEAR * monthly - annual
            current = current + spm_unit.sum(where(entered & ~foster_child, change, 0))
        return annual_pass | (unemployed & (current <= limit))
