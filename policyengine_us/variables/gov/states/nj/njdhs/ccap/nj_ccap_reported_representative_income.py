from policyengine_us.model_api import *


class nj_ccap_reported_representative_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Reported representative monthly income for New Jersey CCAP"
    definition_period = MONTH
    unit = USD
    # Zero is a valid report. A negative value requests the estimate.
    default_value = -1
    defined_for = StateCode.NJ
    reference = "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=38"
