from policyengine_us.model_api import *


def ordinary_countable_earned_income(spm_unit, period, parameters):
    rate = parameters(period).gov.states.ok.dhs.tanf.income.disregard.rate
    after_work_expense = add(
        spm_unit, period, ["ok_tanf_earned_income_after_work_expense_person"]
    )
    return after_work_expense * (1 - rate)


class ok_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 63, 65
        "https://acf.gov/sites/default/files/documents/ofa/13th_tanf_report_to_congress_final.pdf#page=63",
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        after_work_expense = add(
            spm_unit, period, ["ok_tanf_earned_income_after_work_expense_person"]
        )
        rate = parameters(period).gov.states.ok.dhs.tanf.income.disregard.rate
        eid_eligible = spm_unit("ok_tanf_eid_eligible", period)
        disregard = where(eid_eligible, after_work_expense * rate, 0)
        return max_(after_work_expense - disregard, 0)

    def formula_2020_07_01(spm_unit, period, parameters):
        eid_eligible = spm_unit("ok_tanf_eid_eligible", period)
        ordinary_earned = ordinary_countable_earned_income(spm_unit, period, parameters)
        return where(eid_eligible, 0, ordinary_earned)
