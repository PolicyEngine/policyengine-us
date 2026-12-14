from policyengine_us.model_api import *


class ga_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1530/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1347/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        # Chart 1530.1 excludes the wages of a dependent child under 19 who
        # is a full- or part-time student in school. Section 1347 counts
        # college as school. A minor heading their own case is not a
        # dependent.
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        is_student = (
            person("is_full_time_student", period.this_year)
            | person("is_in_secondary_school", period.this_year)
            | person("is_part_time_college_student", period.this_year)
        )
        under_student_age = person("monthly_age", period) < p.student
        student_child = is_dependent & is_student & under_student_age
        earned = person("tanf_gross_earned_income", period)
        return where(student_child, 0, earned)
