from policyengine_us.model_api import *


class vt_reach_up_disability_delays_completion(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Reach Up delay solely due to documented disability"
    documentation = "A documented disability is the sole reason the student cannot complete secondary education before the age limit."
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=33"
