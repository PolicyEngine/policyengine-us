from policyengine_us.model_api import *


class ut_fep_test_2_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah FEP net income for the Standard Needs Budget test"
    unit = USD
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211"
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep.income.deductions
        disregard = p.earned_income_disregard
        person = spm_unit.members
        recent_receipt = np.logical_or.reduce(
            [
                person("ut_fep_received_cash_assistance", period.offset(-month))
                for month in range(1, disregard.lookback_months + 1)
            ]
        )
        earned = person("ut_fep_earned_income_after_work_expense", period)
        countable_earned = spm_unit.sum(earned * (1 - recent_receipt * disregard.rate))
        unearned = add(spm_unit, period, ["ut_fep_gross_unearned_income_person"])
        child_support = add(spm_unit, period, ["child_support_expense"])
        return countable_earned + unearned - child_support
