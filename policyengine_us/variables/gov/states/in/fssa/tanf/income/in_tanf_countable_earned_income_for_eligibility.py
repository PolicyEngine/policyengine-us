from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)

# The state directory name "in" is a Python keyword.
is_clear_member = import_module(
    "policyengine_us.variables.gov.states.in.fssa.tanf.income.in_tanf_gross_income"
).is_clear_member


class in_tanf_countable_earned_income_for_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana TANF countable earned income for eligibility determination"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iar.iga.in.gov/code/2026/470/10.3#470-10.3-4-4",
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-14-2-3",
        # PDF pages 6, 11
        "https://www.in.gov/fssa/dfr/files/2800.pdf#page=6",
        # PDF pages 38-40
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=38",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        # All deductions ($90 work expense, $30 flat, one-third disregard) are
        # applied per earner per 470 IAC 10.3-4-4(c).
        p = parameters(period).gov.states["in"].fssa.tanf.income.deductions
        one_third = p.eligibility.earned_income_disregard
        flat = p.eligibility.flat_disregard
        person = spm_unit.members
        participating = person("in_tanf_is_participating_member", period)
        profit = farm_and_partnership_profit(person, period.this_year) / MONTHS_IN_YEAR
        if np.any(profit > 0):
            profit = where(is_clear_member(person, period.this_year), profit, 0)
        gross_earned = where(
            participating, person("tanf_gross_earned_income", period) + profit, 0
        ).astype(np.float64)

        # (c)(1): $90 per earner
        after_work_expense = max_(gross_earned - p.work_expense.amount, 0)
        # (c)(2): $30 per earner
        after_flat = max_(after_work_expense - flat.amount, 0)
        # (c)(3): 1/3 per earner
        after_one_third = after_flat * (1 - one_third.rate)

        # Without the earner's own month, the calendar month stands in for an
        # enrolled earner's month in January through April, and the $30
        # disregard applies in every later month. Applicants get neither.
        entered = person("in_tanf_one_third_disregard_month", period)
        estimate = where(
            person.spm_unit("is_tanf_enrolled", period), period.start.month, 0
        )
        month = where(entered >= 0, entered, estimate)

        return spm_unit.sum(
            select(
                [
                    (month >= 1) & (month <= one_third.months),
                    (month >= 1) & (month <= one_third.months + flat.months),
                ],
                [after_one_third, after_flat],
                default=after_work_expense,
            )
        )
