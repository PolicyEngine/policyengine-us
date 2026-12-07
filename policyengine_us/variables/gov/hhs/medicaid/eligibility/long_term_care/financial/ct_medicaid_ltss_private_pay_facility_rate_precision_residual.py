from policyengine_us.model_api import *


class ct_medicaid_ltss_private_pay_facility_rate_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Connecticut LTCF monthly private-pay rate precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = "Internal float64 precision residual for ct_medicaid_ltss_private_pay_facility_rate."
    reference = "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Common-Elements/Uniform-Policy-Manual/552035doc.doc"

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
