from policyengine_us.model_api import *


class dc_pap_expected_to_graduate_by_19(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "Expected to graduate from secondary school or equivalent training by the 19th birthday"
    reference = "https://code.dccouncil.gov/us/dc/council/laws/docs/12-241.pdf#page=4"
