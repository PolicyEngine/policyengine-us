from policyengine_us.model_api import *


class de_poc(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Delaware Purchase of Care benefit amount"
    definition_period = MONTH
    defined_for = "de_poc_eligible"
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=28",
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
        family_payment = max_(capped_expenses - copay, 0)

        # DSSM 11003.7.8(1)(D) exempts referred children from the income test.
        # Apply the 11004.7(2)(C) fee waiver to their authorizations. An eligible
        # sibling's ordinary fee applies only to the sibling's care.
        referred = person("de_poc_dfs_referred_child", period)
        ordinary = person("de_poc_eligible_child", period) & ~referred
        mixed = spm_unit.any(referred) & spm_unit.any(ordinary)
        expenses = person("pre_subsidy_childcare_expenses", period)
        referred_expenses = spm_unit.sum(where(referred, expenses, 0))
        referred_cap = spm_unit.sum(where(referred, weekly_rate, 0)) * weeks_per_month
        referred_payment = max_(min_(referred_expenses, referred_cap), 0)
        ordinary_expenses = spm_unit.sum(where(ordinary, expenses, 0))
        ordinary_cap = spm_unit.sum(where(ordinary, weekly_rate, 0)) * weeks_per_month
        ordinary_payment = where(
            spm_unit("de_poc_income_eligible", period),
            max_(min_(ordinary_expenses, ordinary_cap) - copay, 0),
            0,
        )
        return where(mixed, referred_payment + ordinary_payment, family_payment)
