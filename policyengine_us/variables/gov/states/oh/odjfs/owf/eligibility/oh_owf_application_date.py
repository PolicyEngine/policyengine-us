from policyengine_us.model_api import *


class oh_owf_application_date(Variable):
    value_type = date
    entity = SPMUnit
    label = "Ohio Works First application date"
    definition_period = MONTH
    documentation = (
        "Enter the application date determined by the county agency in the "
        "month of application."
    )
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-2-01"
