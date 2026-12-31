from datetime import date

from policyengine_us.model_api import *


class il_ccap_determination_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    label = "Date of the latest Illinois CCAP application or redetermination"
    defined_for = StateCode.IL
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2016-09-30/pdf/2016-22986.pdf#page=142"
    )
    default_value = date.max
