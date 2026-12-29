from policyengine_us.model_api import *


class ks_ccap_self_employment_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Kansas CCAP gross self-employment earnings for the activity test"
    unit = USD
    definition_period = YEAR
    default_value = -1
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm7122.htm"
    documentation = (
        "Gross business earnings for the weeks worked, including countable "
        "business capital gains and excluding the cost of goods sold. "
        "Use -1 when gross earnings are unavailable."
    )
