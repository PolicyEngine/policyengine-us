from policyengine_us.model_api import *


class oh_owf_application_date(Variable):
    value_type = date
    entity = SPMUnit
    label = "Ohio Works First application date"
    definition_period = MONTH
    documentation = (
        "Any applicant may enter the county-determined date in the month of "
        "application. Payment starts that day unless already enrolled. If eligible "
        "that month, the group uses the continuing income test for the rest of the year."
    )
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-2-01"
