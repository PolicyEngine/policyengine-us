from policyengine_us.model_api import *


class ia_fip_qualified_entry_date(Variable):
    value_type = date
    default_value = date.min
    entity = Person
    label = "Start date of the five-year Iowa FIP waiting period"
    definition_period = YEAR
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=9"
    )
    documentation = (
        "Supply the date of entry in qualified status or the date qualified "
        "status began after entry, in each modeled year. When unavailable, "
        "Iowa FIP uses the shared years_since_us_entry input, whose default "
        "of five years treats an unreported entry as past the wait."
    )
