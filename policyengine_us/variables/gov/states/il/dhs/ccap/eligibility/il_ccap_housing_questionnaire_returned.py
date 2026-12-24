from policyengine_us.model_api import *


class il_ccap_housing_questionnaire_returned(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP housing questionnaire returned on time"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=145161"
