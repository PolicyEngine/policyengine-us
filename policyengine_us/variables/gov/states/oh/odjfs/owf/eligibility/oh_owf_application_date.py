from policyengine_us.model_api import *


class oh_owf_application_date(Variable):
    value_type = date
    entity = SPMUnit
    label = "Ohio Works First application date"
    definition_period = MONTH
    documentation = (
        "Any applicant may enter the county-determined date in the month of "
        "application. From October 2016, no payment precedes the year's first "
        "application, unless the group is enrolled or reports an exit later in "
        "the year than the month being evaluated. An application that was "
        "turned down also counts as the first one. After qualifying, the group "
        "keeps the continuing income test within the year unless out for more "
        "than four months."
    )
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-2-01"
