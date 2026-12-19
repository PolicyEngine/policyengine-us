from policyengine_us.model_api import *


class nj_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "New Jersey CCAP collectible family co-payment"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_15%20CHILD%20CARE%20SERVICES.PDF#page=87"

    def formula(spm_unit, period, parameters):
        scheduled_copay = spm_unit("nj_ccap_scheduled_copay", period)
        care_bill = spm_unit("nj_ccap_monthly_care_bill", period)
        return min_(scheduled_copay, max_(care_bill, 0))
