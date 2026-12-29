from policyengine_us.variables.gov.states.ak.dpa.atap.income.earned.ak_atap_earnings_month_status import (
    AKATAPEarningsMonthStatus as EarningsMonthStatus,
)
from policyengine_us.model_api import *


class ak_atap_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Alaska ATAP countable earned income per person"
    unit = USD
    definition_period = MONTH
    reference = "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.480&secEnd=7.45.480"
    defined_for = StateCode.AK

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dpa.atap.income
        history_months, recent_receipt = _earnings_history(person, period)
        established_months = person("ak_atap_prior_earnings_months", period)
        qualifying_months = where(
            established_months >= 0, established_months, history_months
        )

        later_rates = p.work_incentive.later_rates
        established = established_months >= 0
        if later_rates.thresholds:
            established |= history_months >= later_rates.thresholds[0]
        # An established count preserves recent receipt, but cannot create it.
        if (recent_receipt & ~established).any():
            recent_receipt &= established | ~_receipt_gap(person, period)

        # Under 7 AAC 45.480(a)(1)(B), the $90 deduction tests need
        # after four months without payment. For an enrolled family's
        # grant, subsection (b) uses $150 plus the percentage.
        current_enrollment = person.spm_unit("is_tanf_enrolled", period)
        use_incentive = person("ak_atap_work_incentive_eligible_person", period) & (
            recent_receipt | current_enrollment
        )

        rate = p.work_incentive.rate
        if later_rates.thresholds:
            rate = where(
                qualifying_months >= later_rates.thresholds[0],
                later_rates.calc(qualifying_months),
                rate,
            ).astype(np.float32)

        gross_earned = person("tanf_gross_earned_income", period)
        initial = max_(gross_earned - p.deductions.initial_work_deduction, 0)
        after_flat = max_(gross_earned - p.work_incentive.flat, 0)
        return where(use_incentive, after_flat - after_flat * rate, initial)


def _receipt_gap(person, period):
    # A break can run through the end of the reporting year. Across
    # years, distinguish a gap between payments from a returning applicant.
    simulation = person.simulation
    months = simulation.get_holder("receives_tanf").get_input_periods(
        simulation.branch_name
    )
    before = person.filled_array(False)
    paid_this_year = person.filled_array(False)
    resumed = person.filled_array(False)
    if period not in months:
        return before
    for month in months:
        if month.unit != MONTH or month.size != 1:
            continue
        if month.start < period.start:
            paid = person.spm_unit("receives_tanf", month)
            before |= paid
            if month.this_year == period.this_year:
                paid_this_year |= paid
        elif month.start > period.start:
            resumed |= person.spm_unit("receives_tanf", month)
    unpaid = ~person.spm_unit("receives_tanf", period)
    return unpaid & (paid_this_year | (before & resumed))


def _prior_input_months(person, period, variable):
    simulation = person.simulation
    return {
        month
        for month in simulation.get_holder(variable).get_input_periods(
            simulation.branch_name
        )
        if month.unit == MONTH and month.size == 1 and month.start < period.start
    }


def _earnings_history(person, period):
    individual_months = _prior_input_months(
        person, period, "ak_atap_received_benefits_person"
    )
    payment_months = _prior_input_months(person, period, "receives_tanf")
    enrollment_months = _prior_input_months(person, period, "is_tanf_enrolled")
    status_months = _prior_input_months(person, period, "ak_atap_earnings_month_status")
    months_with_earnings = person.filled_array(0, dtype=int)
    recent_receipt = person.filled_array(False)
    # Section 45.480(a) looks back four full months, excluding this month.
    first_recent_month = period.offset(-4).start

    for month in sorted(
        individual_months | payment_months | enrollment_months | status_months
    ):
        alaska = person.household("state_code", month.this_year) == StateCode.AK
        paid = person.filled_array(False)
        if month in individual_months or month in payment_months:
            paid = person("ak_atap_received_benefits_person", month)
        # Only an explicit individual record overrides enrollment.
        if month in enrollment_months and month not in individual_months:
            enrolled = person.spm_unit("is_tanf_enrolled", month)
            paid = paid | (
                enrolled & person("ak_atap_work_incentive_eligible_person", month)
            )

        if month in status_months:
            status = person("ak_atap_earnings_month_status", month)
            no_payment = (status == EarningsMonthStatus.BELOW_MINIMUM_PAYMENT) | (
                status == EarningsMonthStatus.PAYMENT_REFUSED
            )
            excluded = (status == EarningsMonthStatus.SUSPENDED) | (
                status == EarningsMonthStatus.INELIGIBLE
            )
            paid = paid & ~no_payment & ~excluded
            qualifies = (
                paid
                | no_payment
                | (status == EarningsMonthStatus.DEDUCTION_DENIED)
                | (status == EarningsMonthStatus.PENALTY)
            )
        else:
            qualifies = paid

        if month.start >= first_recent_month:
            recent_receipt |= alaska & paid
        if (alaska & qualifies).any():
            earned = person("tanf_gross_earned_income", month)
            months_with_earnings += alaska & qualifies & (earned > 0)

    return months_with_earnings, recent_receipt
