from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)


class me_tanf_earned_income_after_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF earned income after disregard per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=55",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=8",
        # 10-144 C.M.R. Ch. 331, Ch. IV, Section E(4)
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=9",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        # Per 22 M.R.S. Section 3762(3)(B)(7-D)(c):
        # Each individual who is employed is eligible for:
        # i. $108 flat deduction; and
        # ii. 50% disregard of remaining earnings
        p = parameters(period).gov.states.me.dhhs.tanf.earned_income

        gross_earned = person("me_tanf_gross_earned_income", period)

        year = period.this_year
        in_secondary_school = person("is_in_secondary_school", year)
        # A monthly report of part-time school outweighs the year's answer.
        full_time_student = person("me_tanf_is_full_time_student", year) & ~person(
            "me_tanf_part_time_secondary_student", period
        )
        dependent_child = person("me_tanf_is_child_in_assistance_unit", period)

        # Secondary enrollment without a full-time flag can be part-time study.
        part_time_student = in_secondary_school | person(
            "is_part_time_college_student", year
        )
        weekly_hours = person("weekly_hours_worked_before_lsr", year)
        exclusion = p.student_wage_exclusion
        qualifies = full_time_student | (
            part_time_student & (weekly_hours < exclusion.full_time_work_hours)
        )
        exclude_wages = exclusion.in_effect & dependent_child & qualifies
        wages = person("employment_income_before_lsr", period)
        gross_earned = gross_earned - where(exclude_wages, wages, 0)

        # Apply flat deduction first
        after_flat = max_(gross_earned - p.flat_deduction, 0)

        # Apply percentage disregard (50% excluded = 50% counted)
        counted = after_flat * (1 - p.percentage_disregard)
        return where(counts_income(person, period), counted, 0)
