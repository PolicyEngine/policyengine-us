from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    nearest_cents,
)
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._requalifying_pay import (
    has_requalifying_pay,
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
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        wage_cents = nearest_cents(wages).astype(int)
        has_requalified = has_requalifying_pay(wage_cents, person, period, parameters)
        return ~paid_in_prior_benefit_year | has_requalified
