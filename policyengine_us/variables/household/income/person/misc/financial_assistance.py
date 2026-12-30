from policyengine_us.model_api import *


class financial_assistance(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "financial assistance"
    documentation = (
        "Cash financial assistance from friends or relatives outside the household."
    )
    unit = USD
    definition_period = YEAR
