from policyengine_us.model_api import *


class medicaid_medically_needy_student_expected_to_finish_before_19(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Expected to finish secondary school or equivalent training before age 19"
    documentation = (
        "For medically needy Medicaid, assume timely completion for enrolled "
        "students unless the applicant reports otherwise. This matches the "
        "proxy used for the dependent child of a Medicaid caretaker."
    )
    default_value = True
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/001/",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-1_Age_of_a_Dependent_Child_for_Family_Medicaid_.htm",
        # PDF pages 334-335
        "https://bfa.wv.gov/media/40020/download?inline#page=334",
    )
