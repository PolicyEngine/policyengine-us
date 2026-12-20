from policyengine_us.model_api import *


def _is_unit_caretaker(person, period):
    """Identify adult/head caretakers whose earnings are not child-exempt."""
    year = period.this_year
    spm_unit = person.spm_unit
    is_hh_head = person("is_household_head", year)
    is_spouse = (person.marital_unit.nb_persons() >= 2) | person(
        "is_tax_unit_spouse", year
    )
    age = person("age", year)
    # When is_household_head is not explicitly supplied, identify the unit's
    # caretaker(s) as the oldest member(s) when no older adult (>= 19) is
    # present and the member either cares for a younger member or is 18+.
    # A non-head minor parent living with an older parent/caretaker remains a
    # child per DSHS EA-Z Manual (Age Requirements; Income - Special Types).
    needs_head = ~spm_unit.any(is_hh_head)
    oldest = age == spm_unit.max(age)
    has_younger_member = age > spm_unit.min(age)
    implied_head = needs_head & oldest & (has_younger_member | (age >= 18))
    return is_hh_head | is_spouse | implied_head


class wa_tanf_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Washington TANF student earnings exemption"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=74.08A.230",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-404-0005",
        "https://www.dshs.wa.gov/income-special-types",
        "https://www.dshs.wa.gov/age-requirements",
    )
    defined_for = StateCode.WA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dshs.tanf.income
        year = period.this_year
        age = person("age", year)
        is_minor = person("is_child", year)
        full_time_student = person("is_full_time_student", year)
        # DSHS EA-Z Manual (Income - Special Types, item 3; Jan 2018 rev #990):
        # exclude earnings of any enrolled dependent child through age 17
        # regardless of full/part-time status or weekly hours worked.
        enrolled_minor = is_minor & (
            full_time_student
            | person("is_in_secondary_school", year)
            | person("is_part_time_college_student", year)
            | person("technical_institution_student", year)
        )
        # WAC 388-450-0070(2)(a) & WAC 388-404-0005(1)(b): full-time secondary
        # dependent students under age 19 also qualify for TANF child disregard.
        secondary_student_under_max_age = (
            (age < p.student_secondary_max_age)
            & person("is_in_secondary_school", year)
            & full_time_student
        )
        return (enrolled_minor | secondary_student_under_max_age) & ~_is_unit_caretaker(
            person, period
        )
