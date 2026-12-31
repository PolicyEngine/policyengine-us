from policyengine_us.model_api import *


class pa_tanf_work_expense_reimbursement(Variable):
    value_type = float
    entity = SPMUnit
    label = "Pennsylvania TANF work expense reimbursement"
    unit = USD
    definition_period = MONTH
    defined_for = "pa_tanf_eligible"
    reference = "http://services.dpw.state.pa.us/OIMPolicyManuals/OIMArchive/2019-1/CASH/137_Cash_Initiatives/137.4_Work_Expense_Reimbursement.htm"

    def formula_2009_04_01(spm_unit, period, parameters):
        work_expense = parameters(period).gov.states.pa.dhs.tanf.income.work_expense
        if work_expense.deduction_applies:
            return 0

        person = spm_unit.members
        adult = person("age_in_month", period) >= 18
        earned_income = person("pa_tanf_gross_earned_income", period)
        working_adult = spm_unit.any(adult & (earned_income > 0))
        return working_adult * work_expense.reimbursement
