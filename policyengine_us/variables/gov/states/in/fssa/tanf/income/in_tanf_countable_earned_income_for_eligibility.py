from policyengine_us.model_api import *


class in_tanf_countable_earned_income_for_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana TANF countable earned income for eligibility determination"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iar.iga.in.gov/code/2026/470/10.3#470-10.3-4-4",
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-14-2-3",
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=40",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].fssa.tanf.income.deductions
        disregard = p.eligibility.earned_income_disregard
        person = spm_unit.members
        gross_earned = person("tanf_gross_earned_income", period)

        # (c)(1): $90 per earner
        after_work_expense = max_(gross_earned - p.work_expense.amount, 0)

        is_enrolled = person.spm_unit("is_tanf_enrolled", period)
        disregard_month = person.spm_unit("in_tanf_one_third_disregard_month", period)
        has_disregard_history = disregard_month >= 0
        disregard_month = where(
            has_disregard_history, disregard_month, period.start.month
        )

        # (c)(2): $30 per enrolled earner
        after_flat = max_(after_work_expense - p.eligibility.flat_disregard.amount, 0)

        # (c)(3): One-third per enrolled earner in the first four disregard months.
        in_one_third_phase = (disregard_month > 0) & (
            disregard_month <= disregard.months
        )
        denominator = disregard.fraction_denominator
        with_one_third = where(
            has_disregard_history,
            after_flat.astype(float) * (denominator - 1) / denominator,
            after_flat * (1 - disregard.rate),
        )
        enrolled_countable = where(in_one_third_phase, with_one_third, after_flat)

        # Sum per-earner results to unit level
        return spm_unit.sum(where(is_enrolled, enrolled_countable, after_work_expense))
