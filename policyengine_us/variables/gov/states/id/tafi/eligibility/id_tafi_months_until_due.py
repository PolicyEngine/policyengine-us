from policyengine_us.model_api import *


class id_tafi_months_until_due(Variable):
    value_type = int
    entity = Person
    label = "Calendar months until expected delivery for Idaho TAFI"
    documentation = (
        "Expected delivery calendar month minus the eligibility calendar "
        "month, accounting for the year and ignoring the day of the month. "
        "Zero denotes delivery due this month and -1 denotes unknown."
    )
    definition_period = MONTH
    default_value = -1
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=10"
    )
