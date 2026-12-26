from policyengine_us.model_api import *


class mn_mfip_has_exempt_student_earnings(Variable):
    value_type = bool
    entity = Person
    label = "Student whose earnings don't count for Minnesota MFIP"
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.2",
        "https://www.revisor.mn.gov/statutes/2015/cite/256J.21/pdf#page=2",
        "https://www.revisor.mn.gov/statutes/2015/cite/256J.08/pdf#page=6",
    )
    documentation = """
    Since August 2016, a full-time student under 18 or a parent under 20
    enrolled at least half time. Part-time college enrollment counts as at
    least half time. For a parent under 20 attending secondary school half
    time, enter true directly because there is no input for that schedule.
    Before, a minor child in an elementary or secondary school, including an
    18-year-old in secondary school full time who isn't a parent. That rule also
    allowed half-time attendance, which the yearly inputs don't show, and asked
    whether an 18-year-old lived with a parent, which isn't checked. The model
    takes ages 5 to 17 as in school full time unless is_full_time_student says
    otherwise. Enter this variable when a month is different. An entry for one
    person, here or in is_full_time_student, sets everybody without an entry to
    false, so enter it for each person in the run.
    """
    defined_for = StateCode.MN

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        secondary = person("is_in_secondary_school", year)
        college = person("is_full_time_college_student", year)
        in_school = (secondary | person("is_in_k12_school", year)) & ~college
        older_child = (age < 19) & secondary & ~person("is_parent", year)
        minor_child = (age < 18) | older_child
        return minor_child & in_school & person("is_full_time_student", year)

    def formula_2016_08_01(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        full_time = person("is_full_time_student", year)
        at_least_half_time = full_time | person("is_part_time_college_student", year)
        young_parent = (age < 20) & person("is_parent", year)
        return ((age < 18) & full_time) | (young_parent & at_least_half_time)
