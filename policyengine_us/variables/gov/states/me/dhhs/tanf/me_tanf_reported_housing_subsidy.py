from policyengine_us.model_api import *


class me_tanf_reported_housing_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Reported annual rent subsidy for Maine TANF"
    documentation = "Verified rent subsidy for the unit, including a reported zero. A negative value means no amount was supplied."
    unit = USD
    definition_period = YEAR
    default_value = -1
