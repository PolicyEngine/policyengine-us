from policyengine_us.model_api import *


class is_eitc_specified_student(Variable):
    value_type = bool
    entity = Person
    label = "Specified student for the 2021 EITC age rule"
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=150"
    documentation = (
        "Whether the person was an eligible student under IRC section 25A(b)(3) "
        "for at least five calendar months during 2021. Supply this input when "
        "enrollment duration and intensity are known. Full-time student status "
        "serves as a proxy when this input is absent."
    )

    def formula_2021(person, period, parameters):
        return person("is_full_time_student", period)

    def formula_2022(person, period, parameters):
        return False
