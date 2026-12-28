from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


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

        eligible = person("de_poc_eligible_child", period)
        referred = person("de_poc_dfs_referred_child", period)
        ordinary_eligible = (
            eligible
            & person.spm_unit("de_poc_income_eligible", period)
            & person.spm_unit("de_poc_activity_eligible", period)
        )
        expenses = person("pre_subsidy_childcare_expenses", period)
        child_payment = max_(min_(expenses, weekly_rate * weeks_per_month), 0)
        paid = referred | ordinary_eligible
        # Use individual caps only when every eligible child has a bill,
        # including an explicitly reported zero (DSSM 11006.3–11006.4).
        entered = reported(person, "pre_subsidy_childcare_expenses", period.this_year)
        complete = ~spm_unit.any(eligible & ~entered)
        individual = spm_unit.sum(where(paid, child_payment, 0))
        # Split a pooled bill among eligible children, then cap the paid share.
        share = (
            pre_subsidy_childcare_expenses
            * spm_unit.sum(paid)
            / max_(spm_unit.sum(eligible), 1)
        )
        paid_cap = spm_unit.sum(where(paid, weekly_rate, 0)) * weeks_per_month
        authorized_expenses = where(complete, individual, min_(share, paid_cap))
        dfs_case = spm_unit.any(person("de_poc_has_active_dfs_referral", period))
        return max_(where(dfs_case, authorized_expenses, capped_expenses) - copay, 0)
