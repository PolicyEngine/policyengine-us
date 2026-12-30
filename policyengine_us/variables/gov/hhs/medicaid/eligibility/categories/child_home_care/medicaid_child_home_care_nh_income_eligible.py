from policyengine_us.model_api import *


class medicaid_child_home_care_nh_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "New Hampshire child passes the HC-CSD income test"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.225",
        "https://gc.nh.gov/rsa/html/XII/167/167-3-f.htm",
    )
    documentation = "Use the HC-CSD income determination excluding parental deeming. The income ceiling for adults receiving nursing care is not a substitute for this determination."
