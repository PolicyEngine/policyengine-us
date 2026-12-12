from policyengine_us.model_api import *


class hud_has_larger_unit_accommodation(Variable):
    value_type = bool
    entity = Household
    label = "Leases a larger dwelling under a reasonable accommodation"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/24/982.517#d"
