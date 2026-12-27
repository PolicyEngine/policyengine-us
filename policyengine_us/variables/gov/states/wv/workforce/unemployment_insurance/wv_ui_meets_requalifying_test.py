from policyengine_us.model_api import *


class wv_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the West Virginia UI requalifying test for a later benefit year"
    documentation = """
    The W. Va. Code § 21A-6-1b test for a later benefit year. To be paid, a
    claimant "must have returned to work and earned wages in covered employment
    after the beginning of his previous benefit year equal to or exceeding an
    amount eight times his weekly benefit rate amount established for the
    previous benefit year".

    The test applies whether or not the earlier year paid anything. A claimant
    with no earlier benefit year, the default, meets it whatever the other
    inputs say. The rate multiplied is the earlier year's, not the new claim's.
    An earlier benefit year had a weekly benefit rate, so a prior rate of zero
    fails the test. Wages are compared in whole cents.

    The model tests the wages and not the return to work: the law does not
    settle whether a job that never stopped counts. wv_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-6-1B/",
        "https://workforcewv.org/wp-content/uploads/2025/09/UC-Benefit-Rate-Poster-for-Website-Updated-7.25.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.wv.workforce.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        prior_rate = person(
            "unemployment_insurance_prior_weekly_benefit_amount", period
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * prior_rate.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~has_prior_benefit_year | has_requalified
