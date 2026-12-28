from policyengine_us.model_api import *


class in_ssp_rcap_second_home_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Indiana RCAP second residence qualifies for a resource exemption"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2600.pdf#page=55"
