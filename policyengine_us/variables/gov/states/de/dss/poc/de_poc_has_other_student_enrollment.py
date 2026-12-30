from policyengine_us.model_api import *


class de_poc_has_other_student_enrollment(Variable):
    value_type = bool
    entity = Person
    label = "Has other school enrollment for Delaware Purchase of Care"
    documentation = "Supply when the school and college indicators do not capture enrollment, including college enrollment below half time."
    definition_period = YEAR
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=18"
