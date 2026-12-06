from datetime import date

from policyengine_us.model_api import *


class il_tanf_lpr_admission_date(Variable):
    value_type = date
    entity = Person
    definition_period = YEAR
    default_value = date.max
    label = "Date lawfully admitted for permanent residence for Illinois TANF"
    documentation = (
        "Supply the date permanent residence was granted for each modeled year. "
        "Illinois TANF uses this date to determine the five-year wait for "
        "nonexempt lawful permanent residents. An unspecified date does not "
        "establish completion of the wait."
    )
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/089/089001120A00100R.html",
        "https://www.dhs.state.il.us/page.aspx?item=13183",
    )
    defined_for = StateCode.IL
