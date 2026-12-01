from policyengine_us.model_api import *


class de_poc_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Delaware Purchase of Care family copayment"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=29",
        "https://web.archive.org/web/20260614012446/https://dhss.delaware.gov/dss/childcr/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dss.poc.copay
        countable_income = spm_unit("de_poc_countable_income", period)
        fpg = spm_unit("spm_unit_fpg", period)
        fpl_ratio = where(fpg > 0, countable_income / fpg, 0)
        referred = spm_unit.members("de_poc_dfs_referred_child", period)
        other_child = spm_unit.members("de_poc_eligible_child", period) & ~referred
        ordinary_authorization = spm_unit.any(other_child) & spm_unit(
            "de_poc_income_eligible", period
        )
        dfs_waiver = spm_unit.any(referred) & ~ordinary_authorization
        waived = dfs_waiver | (fpl_ratio <= p.waiver_fpl_rate)
        return where(waived, 0, countable_income * p.rate)
