from policyengine_us.model_api import *


class ky_medicaid_medically_needy_student_is_independent(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Self-supporting or emancipated Kentucky student living independently"
    documentation = (
        "Report true for a self-supporting student or one emancipated by "
        "marriage who has not returned to a parent's or other relative's home "
        "under 907 KAR 20:001, Section 1(19)(a)3 and 5."
    )
    reference = "https://apps.legislature.ky.gov/law/kar/titles/907/020/001/"
