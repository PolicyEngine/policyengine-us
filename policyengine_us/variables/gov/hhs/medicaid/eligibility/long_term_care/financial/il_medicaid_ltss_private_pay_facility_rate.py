from policyengine_us.model_api import *


class il_medicaid_ltss_private_pay_facility_rate(Variable):
    value_type = float
    entity = Person
    label = "Illinois LTCF monthly private-pay rate"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = "Monthly private-pay long-term care facility rate projected to meet Illinois 1-month institutional MANG(AABD) spend-down under 89 Ill. Adm. Code § 120.61(d)(3). Resets to 0 in unspecified months; when 0, falls back to medicaid_ltss_cost_of_care."
    reference = "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.61"

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
