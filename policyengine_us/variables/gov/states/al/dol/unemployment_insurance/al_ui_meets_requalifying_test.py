from policyengine_us.model_api import *


class al_ui_meets_requalifying_test(Variable):
    """The Ala. Code § 25-4-77(a)(6) test for a later benefit year. A claimant
    "who has received benefits in a preceding benefit year" cannot receive
    them in a succeeding one "unless and until" he or she, "subsequent to the
    beginning date of the preceding benefit year, has worked in insured
    employment for which work he or she earned wages equal to at least eight
    times the weekly benefit amount established for the individual in the
    preceding benefit year".

    A claimant not paid in a prior benefit year, the default, meets the test
    whatever the other inputs say. Work after the new claim is filed counts,
    because the bar lasts only "until" the wages are earned. A claimant who
    was paid in a prior benefit year had a weekly benefit amount in it, so a
    prior amount of zero fails the test. Wages are compared in whole cents.
    """

    value_type = bool
    entity = Person
    label = "Meets the Alabama UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.AL
    reference = "https://alaleg.gov/code-of-alabama?section=25-4-77"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Round the threshold, not the weekly amount: rounding before
        # multiplying would multiply the rounding error by eight.
        threshold = p.requalifying_wba_multiple * prior_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100)
        wage_cents = np.round(wages.astype(np.float64) * 100)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
