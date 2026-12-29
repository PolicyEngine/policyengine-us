from policyengine_us.model_api import *


class in_msp_receives_hcbs_waiver(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Indiana MSP applicant or spouse receives home and community-based waiver services"
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=44"

    def formula(person, period, parameters):
        return False
