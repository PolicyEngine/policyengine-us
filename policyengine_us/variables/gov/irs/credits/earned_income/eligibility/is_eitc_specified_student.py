from policyengine_us.model_api import *


class is_eitc_specified_student(Variable):
    value_type = bool
    entity = Person
    label = "Specified student for the 2021 EITC age rule"
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=150",
        "https://www.law.cornell.edu/uscode/text/26/32#n_1_C",
        "https://www.law.cornell.edu/uscode/text/26/25A#b_3",
        "https://www.law.cornell.edu/uscode/text/20/1091#a_1",
    )
    documentation = (
        "Whether the person was an eligible student under IRC section 25A(b)(3) "
        "for at least five calendar months during 2021. The model assumes that "
        "at least half-time college enrollment meets this duration. Set this "
        "input to false if fewer than five months qualify, including when all "
        "college courses overlapped secondary school."
    )

    def formula_2021(person, period, parameters):
        # Earlier secondary attendance does not disqualify later college months.
        return person("is_full_time_college_student", period) | person(
            "is_part_time_college_student", period
        )

    def formula_2022(person, period, parameters):
        return False
