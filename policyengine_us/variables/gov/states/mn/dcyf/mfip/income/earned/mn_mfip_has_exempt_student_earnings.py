from policyengine_us.model_api import *


class mn_mfip_has_exempt_student_earnings(Variable):
    value_type = bool
    entity = Person
    label = "Minor student whose earnings don't count for Minnesota MFIP"
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.2",
        "https://www.revisor.mn.gov/statutes/2015/cite/256J.21/pdf#page=2",
        "https://www.revisor.mn.gov/statutes/2015/cite/256J.08/pdf#page=6",
    )
    documentation = """
    Since August 2016, a person under 18 who is enrolled in school full time.
    Before, a minor child in an elementary or secondary school, including an
    18-year-old in secondary school full time who isn't a parent. That rule also
    allowed half-time attendance, which the yearly inputs don't show, and asked
    whether an 18-year-old lived with a parent, which isn't checked. The model
    takes ages 5 to 17 as in school full time unless is_full_time_student says
    otherwise. Enter this variable when a month is different. An entry for one
    person, here or in is_full_time_student, sets everybody without an entry to
    false, so enter it for each person in the run. The separate rule for
    caregivers under 20 who are in school isn't modeled. Enter true for them.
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
        under_18 = person("age_in_month", period) < 18
        return under_18 & person("is_full_time_student", period.this_year)
