from policyengine_us.model_api import *


class vt_reach_up_expected_to_finish_on_time(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Reach Up expected completion before the student age limit"
    documentation = "Expected to complete secondary education before reaching the applicable age limit. When unknown, assume timely completion while under the limit."
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=33"
    default_value = True
