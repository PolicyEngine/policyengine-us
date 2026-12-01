from policyengine_us.model_api import *


def age_in_month(person, period):
    monthly_age = person("monthly_age", period)
    annual_age = person("age", period.this_year)
    # A partial monthly age input leaves omitted people at zero.
    return where((monthly_age == 0) & (annual_age > 1), annual_age, monthly_age)


def dependent_child_role(person, period):
    is_parent = person("is_parent", period.this_year)
    is_dependent = person("is_tax_unit_dependent", period.this_year)
    lives_with_adult = person.spm_unit.any(age_in_month(person, period) >= 18)
    return ~is_parent | (is_dependent & lives_with_adult)


def in_high_school(person, period):
    year = period.this_year
    return person("is_in_k12_school", year) | person("is_in_secondary_school", year)


class is_ga_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the Georgia TANF dependent child age and school requirements"
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28-.12",
        "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=96",
    )
    defined_for = StateCode.GA

    def formula_1997_07_01(person, period, parameters):
        age = age_in_month(person, period)
        student_age_limit = parameters(
            period
        ).gov.states.ga.dfcs.tanf.income.student_age_limit
        full_time_high_school = in_high_school(person, period) & person(
            "is_full_time_student", period.this_year
        )
        meets_age = (age < 18) | (full_time_high_school & (age < student_age_limit))
        return meets_age & dependent_child_role(person, period)
