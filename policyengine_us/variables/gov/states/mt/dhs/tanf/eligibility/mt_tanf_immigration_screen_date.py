from policyengine_us.model_api import *


class mt_tanf_immigration_screen_date(Variable):
    value_type = date
    entity = Person
    label = "Montana TANF immigration eligibility assessment date"
    documentation = (
        "Date within the assessment month when the five-year wait is tested. "
        "If omitted, the screen uses the first day of the month."
    )
    definition_period = MONTH
    default_value = date.max
    reference = "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=161"
