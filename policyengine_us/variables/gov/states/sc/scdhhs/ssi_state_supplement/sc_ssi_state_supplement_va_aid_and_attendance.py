from policyengine_us.model_api import *


class sc_ssi_state_supplement_va_aid_and_attendance(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "VA Aid and Attendance included in veterans benefits for South Carolina OSS"
    unit = USD
    reference = "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx"
    documentation = (
        "Enter the monthly Aid and Attendance amount included in veterans_benefits."
    )

    def formula(person, period, parameters):
        return 0
