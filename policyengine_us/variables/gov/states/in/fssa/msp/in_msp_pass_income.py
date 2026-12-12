from policyengine_us.model_api import *


class in_msp_pass_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Monthly Indiana MSP income set aside under an approved Plan for Achieving Self-Support"
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=44"
