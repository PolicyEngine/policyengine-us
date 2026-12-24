from policyengine_us.model_api import *


class de_poc_has_active_dfs_referral(Variable):
    value_type = bool
    entity = Person
    label = "Has an active Delaware DFS referral for child care"
    documentation = "Supply for each month the child is active with and referred for child care by the Delaware Division of Family Services."
    definition_period = MONTH
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=16"

    def formula(person, period, parameters):
        # Require confirmation for the month of care.
        return False
