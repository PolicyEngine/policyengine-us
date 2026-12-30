from policyengine_us.model_api import *


class mn_medicaid_worker_application_date(Variable):
    value_type = date
    default_value = date.min
    entity = Person
    definition_period = ETERNITY
    label = "Minnesota MA-EPD application date for the current award"
    documentation = (
        "Applicants must work in the application month and any retroactive "
        "months. If omitted, report only extensions approved after application."
    )
    reference = "https://hcopub.dhs.state.mn.us/epm/2_3_5_1_3.htm"
