from policyengine_us.model_api import *


class il_medicaid_ltss_private_pay_facility_rate_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Illinois LTCF monthly private-pay rate precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = "Internal float64 precision residual for il_medicaid_ltss_private_pay_facility_rate."
    reference = "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.61"

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
