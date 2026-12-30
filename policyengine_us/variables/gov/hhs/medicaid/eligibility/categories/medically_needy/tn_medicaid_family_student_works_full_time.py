from policyengine_us.model_api import *


class tn_medicaid_family_student_works_full_time(Variable):
    entity = Person
    value_type = bool
    label = "Tennessee medically needy student works full time"
    definition_period = MONTH
    documentation = "Report full-time work for the month. A student without this report is treated as working part time."
    reference = "https://www.tn.gov/content/dam/tn/tenncare/documents/ChildMedicallyNeedy.pdf#page=2"
    defined_for = StateCode.TN

    def formula(person, period, parameters):
        return False
