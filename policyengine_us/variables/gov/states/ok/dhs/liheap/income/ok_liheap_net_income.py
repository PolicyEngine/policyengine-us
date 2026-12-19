from policyengine_us.model_api import *


class ok_liheap_net_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Oklahoma LIHEAP net income for regular heating and cooling assistance"
    documentation = (
        "The heating and cooling calculations divide calendar-year net income "
        "by twelve. Without an application month, both use the same average "
        "copay deduction, even when subsidies stop during the year. The "
        "calendar year differs from the October-September federal fiscal year."
    )
    defined_for = StateCode.OK
    reference = (
        # OAC 340:20-1-11(a)(4), (c): do not repeat deductions already
        # applied to ineligible members before the gross-income test.
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=581",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        gross_income = spm_unit("ok_liheap_gross_income", period)
        eligible = person("ok_liheap_immigration_eligible", period)
        personal_deductions = spm_unit.sum(
            person("ok_liheap_income_deductions", period) * eligible
        )
        receives_subsidy = spm_unit("ok_child_care_subsidies", period) > 0
        receives_monthly_subsidy = False
        paid_copays = 0
        for month in period.get_subperiods(MONTH):
            receives_this_month = spm_unit("ok_ccs", month) > 0
            paid_copays = paid_copays + where(
                receives_this_month, spm_unit("ok_ccs_copay", month), 0
            )
            receives_monthly_subsidy = receives_monthly_subsidy | receives_this_month

        # Annual subsidy and copay totals can be supplied without monthly
        # awards. The SPM copay has no payer attribution, so deduct it at net.
        annual_copay = spm_unit("ok_ccs_copay", period)
        copay = where(receives_monthly_subsidy, paid_copays, annual_copay)
        childcare_deduction = where(receives_subsidy, copay, 0)
        return max_(gross_income - personal_deductions - childcare_deduction, 0)
