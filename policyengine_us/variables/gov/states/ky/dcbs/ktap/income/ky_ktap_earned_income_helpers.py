from policyengine_us.model_api import *


def ky_ktap_dependent_care_share(person, period):
    """Assign the deduction to one earner per group under MS 2840 B.2.c."""
    gross_earned = person("ky_ktap_gross_earned_income", period)
    # Rank within each unit so even a tie after rounding has one recipient.
    rank = person.get_rank(person.spm_unit, -gross_earned, gross_earned > 0)
    return rank == 0


def ky_ktap_countable_earnings(person, gross_earned, dependent_care, p, period):
    """Each member's countable earnings under 921 KAR 2:016 Section 5(3).

    Applies the work expense (MS 2840 A), the dependent care disregard
    (MS 2840 B) and the time-limited earned income disregard (MS 2857).
    `p` is `parameters(period).gov.states.ky.dcbs.ktap.income.deductions`.
    """
    after_work_expense = max_(gross_earned - p.work_expense, 0)
    after_dep_care = max_(after_work_expense - dependent_care, 0)
    if p.earned_income_flat_disregard_in_effect:
        eid_rate = p.earned_income_disregard_rate.calc(period.start.month)
        flat = p.earned_income_flat_disregard
        remainder = max_(after_dep_care - flat, 0)
        disregard = flat + eid_rate * remainder
    else:
        # Section 5(3)(e)-(f). Only a timely new job starts a new deduction
        # period. Neither a wage gap nor a raise establishes a new job.
        month = person("ky_ktap_earnings_month", period)
        new_job = person("ky_ktap_timely_new_job", period)
        deduction_month = where(new_job & (month > 0), month, period.start.month)
        eid_rate = p.earned_income_disregard_rate.calc(deduction_month)

        # Section 5(3)(g) uses the same six full months, but also covers
        # raises. The two-election limit applies only to the full exclusion.
        increase = person("ky_ktap_timely_wage_increase", period)
        elected = person("ky_ktap_elected_earnings_exclusion", period)
        prior = person("ky_ktap_prior_earnings_exclusions", period)
        within_period = p.earned_income_disregard_rate.calc(month) > 0
        exclude = (
            elected
            & (new_job | increase)
            & within_period
            & (prior < p.earnings_exclusion_limit)
            & person("is_adult", period.this_year)
        )
        disregard = where(exclude, after_dep_care, eid_rate * after_dep_care)
    return max_(after_dep_care - disregard, 0)
