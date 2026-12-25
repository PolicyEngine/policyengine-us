from policyengine_us.model_api import *


class mn_ccap_activity_end_date(Variable):
    value_type = date
    default_value = date.max
    entity = SPMUnit
    definition_period = MONTH
    label = "Date a Minnesota CCAP caretaker permanently ended all authorized activity"
    documentation = (
        "Supply the date in each month the permanent end remains in effect. "
        "For completed job search outside an employment plan, also set "
        "mn_ccap_job_search_ended to exclude the extension. "
        "Leave unset once the caretaker resumes authorized activity."
    )
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/rules/3400.0175/"
