from policyengine_us.model_api import *


class medicaid_medically_needy_student_program_end_date(Variable):
    value_type = date
    entity = Person
    definition_period = YEAR
    label = "Expected completion date of the medically needy student's program"
    documentation = (
        "Enter the last day of the qualifying secondary or equivalent program. "
        "Use the expected end of the program even when the graduation ceremony "
        "is later. A scheduled break alone does not end enrollment."
    )
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/001/",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-1_Age_of_a_Dependent_Child_for_Family_Medicaid_.htm",
        "https://bfa.wv.gov/media/40020/download?inline#page=334",
    )
