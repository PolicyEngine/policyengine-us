from policyengine_us.model_api import *


class de_poc_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Delaware Purchase of Care"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=16"

    def formula(spm_unit, period, parameters):
        has_eligible_child = add(spm_unit, period, ["de_poc_eligible_child"]) > 0
        has_referred_child = spm_unit.any(
            spm_unit.members("de_poc_dfs_referred_child", period)
        )
        income_eligible = spm_unit("de_poc_income_eligible", period)
        asset_eligible = spm_unit("is_ccdf_asset_eligible", period.this_year)
        activity_eligible = spm_unit("de_poc_activity_eligible", period)
        # A DFS referral establishes the child's need (DSSM 11003.8(C)).
        ordinary_eligible = has_eligible_child & income_eligible & activity_eligible
        return asset_eligible & (has_referred_child | ordinary_eligible)
