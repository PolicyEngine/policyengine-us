from policyengine_us.model_api import *


class me_tanf_shelter_cost_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "Countable share of reported shelter costs for Maine TANF"
    documentation = (
        "Use zero for voluntary payments to an outside leaseholder and the "
        "verified prorated share for a child-only caretaker or a leaseholder "
        "excluded for SSI or State Supplement. The default assumes the unit "
        "is responsible for all reported costs."
    )
    unit = "/1"
    definition_period = MONTH
    default_value = 1
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=11"
