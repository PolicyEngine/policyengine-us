from policyengine_us.model_api import *


class medicaid_worker_buy_in_work_extension_start_date(Variable):
    entity = Person
    value_type = date
    definition_period = ETERNITY
    default_value = date.min
    label = "First approved month of a Medicaid worker buy-in interruption"
    documentation = (
        "Enter a date in the first approved month of the current interruption "
        "in Indiana, Iowa or Michigan, even when that month was in an earlier "
        "year. In Iowa the period starts the month after the last month worked. "
        "Only the year and month matter. If omitted, each reported approval "
        "is assumed to be within the state time limit. The date does not "
        "establish approval for any month."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-9-5",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://hhs.iowa.gov/media/4012/download#page=116",
        "https://legislature.mi.gov/documents/2013-2014/publicact/pdf/2014-PA-0518.pdf#page=2",
    )
