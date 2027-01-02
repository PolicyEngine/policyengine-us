from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.dhs.tanf.income.pa_tanf_gross_unearned_income import (
    receives_ssi,
)


class pa_tanf_earned_income_after_deductions_person(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania TANF earned income after deductions per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "http://services.dpw.state.pa.us/oimpolicymanuals/cash/160_Income_Deductions/160_2_TANF_Earned_Income_Deductions.htm",
        "https://www.law.cornell.edu/regulations/pennsylvania/55-Pa-Code-SS-183-94",
        "https://www.law.cornell.edu/regulations/pennsylvania/55-Pa-Code-SS-183-53",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dhs.tanf.income

        gross_earned = where(
            receives_ssi(person, period),
            0,
            person("pa_tanf_gross_earned_income", period),
        )
        disregard_eligible = person.spm_unit("pa_tanf_disregard_eligible", period)

        # Apply 50% earned income disregard
        after_eid = gross_earned * (1 - p.deductions.earned_income_disregard.percentage)

        # Apply Work Expense Deduction (WED) only when in effect (post-2020)
        # Before 2020, Work Expense Reimbursement (WER) was used instead (added to benefit)
        wed_amount = where(
            p.work_expense.deduction_applies,
            p.work_expense.deduction,
            0,
        )
        after_wed = max_(after_eid - wed_amount, 0)

        included = ~person("pa_tanf_excluded_relative", period)
        return included * where(disregard_eligible, after_wed, gross_earned)
