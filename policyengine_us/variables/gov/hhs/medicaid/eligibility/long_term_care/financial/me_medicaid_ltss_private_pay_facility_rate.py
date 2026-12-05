from policyengine_us.model_api import *


class me_medicaid_ltss_private_pay_facility_rate(Variable):
    value_type = float
    entity = Person
    label = "Maine nursing facility monthly semi-private private-pay rate"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = "Monthly semi-private room private-pay rate for the Maine nursing facility where the applicant resides under 10-144 C.M.R. ch. 332, §§ 14-1.1(II)(A) and 14-5.2 (gross non-excluded income must be strictly less than this rate; used to offset the 6-month deductible when gross >= Medicaid rate). Resets to 0 in unspecified months; when 0, falls back to medicaid_ltss_cost_of_care."
    reference = (
        "https://www.law.cornell.edu/regulations/maine/10-144-CMR-ch-332-SS-14-5"
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
