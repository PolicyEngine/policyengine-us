from policyengine_us.model_api import *


class medicaid_medically_needy_student_nineteenth_birthday(Variable):
    value_type = date
    entity = Person
    definition_period = YEAR
    label = "Nineteenth birthday for medically needy student eligibility"
    documentation = (
        "Report the exact birthday when an annual age cannot distinguish "
        "completion just before age 19 from completion on or after that date."
    )
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/001/",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-1_Age_of_a_Dependent_Child_for_Family_Medicaid_.htm",
        "https://bfa.wv.gov/media/40020/download?inline#page=334",
    )
