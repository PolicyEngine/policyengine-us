from policyengine_us.model_api import *


class emergency_medicaid_newly_eligible_adult(Variable):
    value_type = bool
    entity = Person
    label = "Emergency Medicaid adult qualifies for the newly eligible federal match"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
        "https://uscode.house.gov/us/usc/t42/s1396d/",
    )
    documentation = "Enter the verified section 1905(y) or (z) expansion matching determination. The adult category alone can include waiver adults. The regular state match applies without a determination."
