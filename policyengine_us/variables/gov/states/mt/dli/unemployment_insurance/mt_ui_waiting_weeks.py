from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    continues_last_years_claim,
)
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    nearest_cents,
)
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._requalifying_pay import (
    has_requalifying_pay,
)


class mt_ui_waiting_weeks(Variable):
    documentation = """
    Unpaid waiting weeks that the model takes out of weeks_unemployed this year.
    A benefit year has one (MCA 39-51-2104(1)(c)). If this is 1, count the
    waiting week in weeks_unemployed. If it is 0, leave out any waiting week that
    falls in this year.

    It is 1 for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank. It is 0 for a claim
    that began earlier, with a negative start day, which has normally served the
    week by January 1.

    One kind of earlier claim gets 1. A week is not a waiting week "unless the
    individual was eligible for benefits during the week"
    (39-51-2104(1)(c)(ii)). So a claimant who first met the test for a later
    benefit year (39-51-2107) this year has the waiting week this year. The model
    sees that if the claim was paid nothing before January 1, so that
    mt_ui_benefits_already_paid is zero, and the covered pay before January 1
    falls short of the test. That pay is:
    - last year's unemployment_insurance_insured_wages_since_prior_benefit_year,
      if last year's inputs describe the same claim, by a claimant marked as paid
      in an earlier benefit year;
    - otherwise, this year's entry of that input less this year's
      employment_income, not counting mt_ui_gross_weekly_earnings for the weeks
      in weeks_unemployed, which come after the test is met. If that income is
      more than the entry, the entry leaves out some of this year's pay. It then
      does not show when the test was met, and this is 0.
    """

    value_type = int
    entity = Person
    label = "Montana UI unpaid waiting weeks this year"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0040/0390-0510-0210-0040.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0070/0390-0510-0210-0070.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dli.unemployment_insurance
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        began_earlier = start_day < 0
        if not np.any(began_earlier):
            return where(began_earlier, 0, p.waiting_weeks)
        covered_pay = "unemployment_insurance_insured_wages_since_prior_benefit_year"
        was_paid = "unemployment_insurance_received_in_prior_benefit_year"
        # Covered pay before this year, in cents: the entry less this year's pay
        # outside the claimed weeks, or last year's entry for the same claim.
        entry = nearest_cents(person(covered_pay, period)).astype(int)
        weekly_earnings = max_(person("mt_ui_gross_weekly_earnings", period), 0)
        pay_in_claimed_weeks = weekly_earnings * person("weeks_unemployed", period)
        # The base is what employment_income holds before labor supply responses,
        # which depend on benefits.
        pay_this_year = nearest_cents(person("employment_income_before_lsr", period))
        other_pay = max_(
            pay_this_year.astype(int) - nearest_cents(pay_in_claimed_weeks).astype(int),
            0,
        )
        pay_before = where(other_pay <= entry, entry - other_pay, entry)
        same_claim = continues_last_years_claim(person, period)
        if np.any(same_claim):
            last_year = period.last_year
            last_entry = nearest_cents(person(covered_pay, last_year)).astype(int)
            pay_before = where(
                same_claim & person(was_paid, last_year), last_entry, pay_before
            )
        first_met_this_year = (
            person(was_paid, period)
            & (person("mt_ui_benefits_already_paid", period) <= 0)
            & ~has_requalifying_pay(pay_before, person, period, parameters)
        )
        return where(began_earlier & ~first_met_this_year, 0, p.waiting_weeks)
