from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    nearest_cents,
)


class mt_ui_meets_requalifying_test(Variable):
    documentation = """
    The MCA 39-51-2107 test for a later benefit year. "An individual who
    received benefits during a benefit year shall perform services for
    remuneration following the initial separation from employment in the
    previous benefit year as a condition for receiving benefits in a second
    benefit year." The work must be covered employment, and the claimant "must
    have earned the lesser of three-thirteenths of the individual's high
    quarter of the individual's second benefit year or six times the
    individual's weekly benefit amount of that same year."

    A claimant not marked as paid in an earlier benefit year, the default,
    meets the test whatever the other inputs say. Both amounts are the new
    claim's. A claimant marked as paid who has no new weekly benefit amount,
    because the base-period tests fail or the second high quarter was left out,
    fails here too. The test reads neither the earlier year's weekly benefit
    amount nor pay from work that is not covered. Amounts are compared in whole
    cents, with three-thirteenths of high quarter wages rounded up to a cent.
    mt_ui says what to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the Montana UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0070/0390-0510-0210-0070.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dli.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        high_quarter_wages = person("mt_ui_high_quarter_wages", period)
        new_wba = person("mt_ui_weekly_benefit_amount", period)
        wage_cents = nearest_cents(wages).astype(int)
        high_quarter_cents = nearest_cents(high_quarter_wages).astype(np.float64)
        # Round 3/13 up to a cent, so that no shortfall passes. Rounding to six
        # decimals first keeps float error from pushing an exact cent up to the next.
        share_cents = np.ceil(
            np.round(p.requalifying_high_quarter_share * high_quarter_cents, 6)
        ).astype(int)
        multiple = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        multiple_cents = np.round(multiple * 100).astype(int)
        threshold_cents = min_(share_cents, multiple_cents)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
