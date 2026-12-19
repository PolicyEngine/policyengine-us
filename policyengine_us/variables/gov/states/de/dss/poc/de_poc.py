from policyengine_us.model_api import *


class de_poc(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Delaware Purchase of Care benefit amount"
    definition_period = MONTH
    defined_for = "de_poc_eligible"
    reference = (
        # PDF pages 30, 39 (DSSM 11004.7.2 and 11006.3–11006.4).
        "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=30",
        "https://web.archive.org/web/20260614012446/https://dhss.delaware.gov/dss/childcr/",
    )

    def formula(spm_unit, period, parameters):
        copay = spm_unit("de_poc_copay", period)
        person = spm_unit.members
        weekly_rate = person("de_poc_maximum_weekly_benefit", period)
        weeks_per_month = WEEKS_IN_YEAR / MONTHS_IN_YEAR
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        monthly_cap = spm_unit.sum(weekly_rate) * weeks_per_month
        capped_expenses = min_(pre_subsidy_childcare_expenses, monthly_cap)

        # In DFS cases, cap each child's expenses at that child's authorized
        # rate before adding payments (DSSM 11006.3–11006.4).
        referred = person("de_poc_dfs_referred_child", period)
        ordinary_eligible = (
            person("de_poc_eligible_child", period)
            & person.spm_unit("de_poc_income_eligible", period)
            & person.spm_unit("de_poc_activity_eligible", period)
        )
        expenses = person("pre_subsidy_childcare_expenses", period)
        child_payment = max_(min_(expenses, weekly_rate * weeks_per_month), 0)
        authorized_expenses = spm_unit.sum(
            where(referred | ordinary_eligible, child_payment, 0)
        )
        dfs_case = spm_unit.any(person("de_poc_has_active_dfs_referral", period))
        return max_(where(dfs_case, authorized_expenses, capped_expenses) - copay, 0)
