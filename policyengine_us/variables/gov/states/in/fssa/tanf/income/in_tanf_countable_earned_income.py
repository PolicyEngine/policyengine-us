from importlib import import_module

from policyengine_us.model_api import *

# The state directory name "in" is a Python keyword.
counted_profit = import_module(
    "policyengine_us.variables.gov.states.in.fssa.tanf.income.in_tanf_gross_income"
).counted_profit


class in_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iar.iga.in.gov/code/2026/470/10.3#470-10.3-4-4",
        # PDF pages 6, 11
        "https://www.in.gov/fssa/dfr/files/2800.pdf#page=6",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].fssa.tanf.income.deductions
        person = spm_unit.members
        participating = person("in_tanf_is_participating_member", period)
        profit = counted_profit(person, period)
        gross_earned = where(
            participating, person("tanf_gross_earned_income", period) + profit, 0
        )
        # 75% disregard per 470 IAC 10.3-4-4(d)(1)
        return spm_unit.sum(gross_earned * (1 - p.benefit.earned_income_disregard.rate))
