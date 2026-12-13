from policyengine_us.model_api import *


class is_rural(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "Is in a rural area"
    reference = "https://www.ecfr.gov/current/title-47/section-54.505#p-54.505(b)(3)(i)"
