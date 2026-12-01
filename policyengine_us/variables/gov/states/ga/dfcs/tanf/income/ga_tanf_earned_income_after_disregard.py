from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    drop_fractional_cents,
)


class ga_tanf_earned_income_after_disregard(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF earned income after work expense disregard"
    unit = USD
    definition_period = MONTH
    # PDF pages 279, 285
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=279"
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.income
        gross_earned = person("ga_tanf_gross_earned_income", period)
        passes_trial = person.spm_unit("ga_tanf_passes_trial_budget", period)
        work_expense = where(passes_trial, p.deductions.work_expense, 0)
        earned = where(
            p.round_net_income,
            drop_fractional_cents(gross_earned, work_expense),
            gross_earned - work_expense,
        )
        return max_(earned, 0)
