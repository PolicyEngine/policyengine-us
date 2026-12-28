from policyengine_us.model_api import *


class mt_tanf_qualified_status_date(Variable):
    value_type = date
    entity = Person
    label = "Start of qualified immigration status for Montana TANF"
    documentation = (
        "Date of first qualified status for the five-year wait or of admission "
        "or designation for seven-year eligibility. Without this date the wait "
        "uses years_since_us_entry bounded by time since known entry. The "
        "seven-year limit uses known refugee admission or the reported time "
        "since designation capped by time since entry. Without a report it "
        "uses entry, then the default duration if entry is unknown."
    )
    definition_period = YEAR
    default_value = date.max
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-1997-11-17/pdf/97-29851.pdf#page=72"
    )
