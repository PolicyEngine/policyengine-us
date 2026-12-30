from policyengine_us.model_api import *


class medicaid_medically_needy_student_expected_to_finish_before_19(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Expected to finish secondary school or equivalent training before age 19"
    documentation = (
        "Compare the expected end of the program to the student's nineteenth "
        "birthday. When either date is unavailable, assume timely completion "
        "unless the caller supplies the agency's determination."
    )
    default_value = True
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/001/",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-1_Age_of_a_Dependent_Child_for_Family_Medicaid_.htm",
        # PDF pages 334-335
        "https://bfa.wv.gov/media/40020/download?inline#page=334",
    )

    def formula(person, period, parameters):
        end = person("medicaid_medically_needy_student_program_end_date", period)
        birthday = person(
            "medicaid_medically_needy_student_nineteenth_birthday", period
        )
        # Core uses the Unix epoch for a date that was not supplied.
        missing = np.datetime64("1970-01-01")
        return (end == missing) | (birthday == missing) | (end < birthday)
