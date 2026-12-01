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
        flat_disregard = p.eligibility.flat_disregard
        person = spm_unit.members
        gross_earned = person("tanf_gross_earned_income", period)

        # Deduct work expenses and apply the income floor per earner.
        after_work_expense = max_(gross_earned - p.work_expense.amount, 0)
        after_flat = max_(after_work_expense - flat_disregard.amount, 0)

        # A supplied month includes qualification, including at reapplication.
        disregard_month = person("in_tanf_one_third_disregard_month", period)
        has_disregard_history = disregard_month >= 0
        in_one_third_phase = (disregard_month > 0) & (
            disregard_month <= disregard.months
        )
        in_flat_window = (disregard_month > 0) & (
            disregard_month <= disregard.months + flat_disregard.months
        )
        denominator = disregard.fraction_denominator
        with_one_third = after_flat.astype(float) * (denominator - 1) / denominator
        history_countable = where(
            in_one_third_phase,
            with_one_third,
            where(in_flat_window, after_flat, after_work_expense),
        )

        # Estimate the disregard for enrolled earners without history.
        is_enrolled = person.spm_unit("is_tanf_enrolled", period)
        estimated_enrolled_countable = where(
            period.start.month <= disregard.months,
            after_flat * (1 - disregard.rate),
            after_flat,
        )
        estimated_countable = where(
            is_enrolled, estimated_enrolled_countable, after_work_expense
        )
        return spm_unit.sum(
            where(has_disregard_history, history_countable, estimated_countable)
        )
