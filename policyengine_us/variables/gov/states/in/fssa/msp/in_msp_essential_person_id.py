from policyengine_us.model_api import *


class in_msp_essential_person_id(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "ID of the co-resident essential caregiver accepted for the Indiana MSP assistance group"
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=44"
