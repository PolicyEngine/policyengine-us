from policyengine_us.model_api import *


class de_poc_dfs_referred_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible Delaware Purchase of Care child with an active DFS referral"
    definition_period = MONTH
    defined_for = "de_poc_eligible_child"
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=16"

    def formula(person, period, parameters):
        return person("receives_or_needs_protective_services", period)
