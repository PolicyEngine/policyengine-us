from policyengine_us.model_api import *


class de_tanf_earned_income_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF earned income deduction"
    unit = USD
    definition_period = MONTH
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=13"
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf.income.deductions
        earnings = spm_unit.members("de_tanf_gross_earned_income", period)
        return spm_unit.sum(min_(max_(earnings, 0), p.work_expense))
