from datetime import date

from policyengine_us.model_api import *


class il_ccap_homeless_approval_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    label = "Start of the Illinois CCAP homelessness approval"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=145161"
    default_value = date.max
    documentation = (
        "Supply the original approval date in every service month, including "
        "after cancellation until a new application. Without a date an "
        "unenrolled family is evaluated as a new applicant and an enrolled "
        "family as a renewal."
    )
