from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


class nh_fanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire FANF gross earned income after the student exclusion"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-80.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    defined_for = StateCode.NH

    def formula(person, period, parameters):
        # Current RSA 167:80 IV(b) and He-W 654.04(a)(5). Earlier years were not checked.
        # K-12 attendance and full-time status default to true at ages 5-17.
        year = period.this_year
        in_school = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        exclude = (
            person("nh_fanf_dependent_child", period)
            & person("is_full_time_student", year)
            & in_school
        )
        profit = farm_and_partnership_profit(person, year)
        earned = person("tanf_gross_earned_income", period) + profit / MONTHS_IN_YEAR
        return where(exclude, 0, earned)
