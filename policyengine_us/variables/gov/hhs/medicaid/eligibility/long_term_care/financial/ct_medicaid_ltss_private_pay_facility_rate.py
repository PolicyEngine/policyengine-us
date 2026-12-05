from policyengine_us.model_api import *


class ct_medicaid_ltss_private_pay_facility_rate(Variable):
    value_type = float
    entity = Person
    label = "Connecticut LTCF monthly private-pay rate"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = "Monthly private-pay long-term care facility rate used to offset prospective six-month HUSKY C medically needy spend-down excess under CT DSS UPM 5520.35(B). Resets to 0 in unspecified months; when 0, falls back to medicaid_ltss_cost_of_care."
    reference = "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Common-Elements/Uniform-Policy-Manual/552035doc.doc"

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
