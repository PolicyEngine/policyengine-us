from policyengine_us.model_api import *


class me_medicaid_ltss_private_pay_facility_rate_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Maine nursing facility monthly semi-private private-pay rate precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = "Internal float64 precision residual for me_medicaid_ltss_private_pay_facility_rate."
    reference = (
        "https://www.law.cornell.edu/regulations/maine/10-144-CMR-ch-332-SS-14-5"
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
