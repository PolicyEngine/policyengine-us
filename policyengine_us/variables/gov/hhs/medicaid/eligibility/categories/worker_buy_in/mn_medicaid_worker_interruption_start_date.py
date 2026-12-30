from policyengine_us.model_api import *


class mn_medicaid_worker_interruption_start_date(Variable):
    value_type = date
    default_value = date.min
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.MN
    label = "First approved month of the current Minnesota MA-EPD interruption"
    documentation = (
        "Defaults to the shared work interruption start date. For successive "
        "approved spells report the applicable start in each month. Medical "
        "leave starts after the last month worked. Job loss starts after "
        "work or final pay ends, whichever is later. A qualifying layoff "
        "on medical leave starts a new spell the next month. Other new "
        "spells require a return to work."
    )
    reference = "https://hcopub.dhs.state.mn.us/epm/2_3_5_1_3.htm"
