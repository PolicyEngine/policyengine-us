from policyengine_us.model_api import *


class is_eitc_specified_student(Variable):
    value_type = bool
    entity = Person
    label = "Specified student for the 2021 EITC age rule"
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=150"
    documentation = (
        "Whether the person was an eligible student under IRC section 25A(b)(3) "
        "for at least five calendar months during 2021. The proxy is college "
        "enrollment of at least half time, or full-time student status when no "
        "elementary or secondary school is reported, for the months in "
        "eitc_specified_student_months. Enter the months there when they are "
        "known."
    )

    def formula_2021(person, period, parameters):
        # IRC 32(n)(1)(C) and 25A(b)(3). Keep the proxy when school type is
        # unknown. 25A(b)(3)(A) applies 20 U.S.C. 1091(a)(1), under which the
        # student must "not be enrolled in an elementary or secondary school".
        # Yearly inputs show neither the months nor the order. Unless
        # eitc_specified_student_months is entered, assume enough months, and
        # assume that a person reported in both secondary school and college
        # attended one after the other.
        p = parameters(period).gov.irs.credits.eitc.eligibility
        college = person("is_full_time_college_student", period) | person(
            "is_part_time_college_student", period
        )
        school = person("is_in_k12_school", period) | person(
            "is_in_secondary_school", period
        )
        student = college | (person("is_full_time_student", period) & ~school)
        months = person("eitc_specified_student_months", period)
        return student & (months >= p.specified_student_months)

    def formula_2022(person, period, parameters):
        return False
