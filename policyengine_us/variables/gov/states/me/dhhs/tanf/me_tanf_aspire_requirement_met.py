from policyengine_us.model_api import *


class me_tanf_aspire_requirement_met(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets the Maine TANF ASPIRE participation requirement"
    definition_period = MONTH
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=10"
