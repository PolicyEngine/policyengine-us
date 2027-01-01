from policyengine_us.model_api import *


class ky_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Kentucky UI requalifying test for a later benefit year"
    documentation = """
    The KRS 341.355 test for a later benefit year: "An otherwise eligible
    worker under this chapter shall be ineligible for benefits for any week in
    a benefit year unless, subsequent to the beginning of the worker's
    immediately preceding benefit year, he or she returned to work and earned
    wages in covered employment equal to at least five (5) times his or her
    weekly benefit rate established for the previous benefit year."

    The model applies the test whether or not the earlier year paid anything.
    A claimant with no earlier benefit year, the default, meets it whatever the
    other inputs say. The rate multiplied is the earlier year's, not the new
    claim's. An earlier benefit year had a weekly benefit rate, so a prior rate
    of zero fails the test. Wages are compared in whole cents. ky_ui says what
    to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=39674#page=1"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ky.elc.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * prior_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~has_prior_benefit_year | has_requalified
