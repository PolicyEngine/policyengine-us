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
        # A reported zero means free care. Missing entries use negative zero,
        # and a calculated share of the family bill is not an entry.
        entered = reported(person, "pre_subsidy_childcare_expenses", period.this_year)
        entered = entered & ~((expenses == 0) & np.signbit(expenses))
        individual = spm_unit.sum(where(paid & entered, child_payment, 0))

        # Deduct full child charges, even for unpaid siblings or care above
        # the reimbursement cap, before splitting the unassigned balance.
        child = eligible | person("is_child", period.this_year)
        assigned = spm_unit.sum(where(child & entered, max_(expenses, 0), 0))
        balance = max_(pre_subsidy_childcare_expenses - assigned, 0)
        missing = eligible & ~entered
        paid_missing = paid & missing
        share = balance * spm_unit.sum(paid_missing) / max_(spm_unit.sum(missing), 1)
        paid_cap = spm_unit.sum(where(paid_missing, weekly_rate, 0)) * weeks_per_month
        authorized_expenses = individual + min_(share, paid_cap)
        dfs_case = spm_unit.any(person("de_poc_has_active_dfs_referral", period))
        return max_(where(dfs_case, authorized_expenses, capped_expenses) - copay, 0)
