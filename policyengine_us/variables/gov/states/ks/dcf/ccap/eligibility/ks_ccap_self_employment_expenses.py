from policyengine_us.model_api import *


class ks_ccap_self_employment_expenses(Variable):
    value_type = float
    entity = Person
    label = "Kansas CCAP verified self-employment expenses for the activity test"
    unit = USD
    definition_period = YEAR
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm7122.htm"
    documentation = (
        "Allowable actual income-producing costs for the same weeks as the "
        "gross earnings input. Exclude the cost of goods sold."
    )
