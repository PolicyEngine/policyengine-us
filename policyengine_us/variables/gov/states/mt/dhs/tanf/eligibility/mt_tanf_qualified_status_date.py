from policyengine_us.model_api import *


class mt_tanf_qualified_status_date(Variable):
    value_type = date
    entity = Person
    label = "Start of qualified immigration status for Montana TANF"
    documentation = (
        "Date the person obtained qualified status for the five-year wait. "
        "If omitted, Montana TANF uses years_since_us_entry as time in "
        "qualified status."
    )
    definition_period = YEAR
    default_value = date.max
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-1997-11-17/pdf/97-29851.pdf#page=72"
    )
