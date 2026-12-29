from policyengine_us.model_api import *


class oh_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Ohio UI requalifying test for a later benefit year"
    documentation = """
    The ORC 4141.01(R)(1) test for a later benefit year. The new application
    is valid only if, since the earlier benefit year began, the claimant has
    worked in at least six weeks in covered employment and has earned in it at
    least "three times the average weekly wage determined for the previous
    benefit year". Both parts are needed.

    The test applies whether or not the earlier year paid anything. A claimant
    with no earlier benefit year, the default, meets it whatever the other
    inputs say. The wage multiplied is the claimant's own for the earlier year,
    not the new claim's and not the statewide average. An earlier benefit year
    had an average weekly wage, so a prior wage of zero fails the test. Pay is
    compared in whole cents. oh_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.01",
        "https://dam.assets.ohio.gov/image/upload/jfs.ohio.gov/EBS/Programs%20Rules%20and%20Resources/OUIO/Valid_Applications.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        prior_aww = person("oh_ui_prior_average_weekly_wage", period)
        weeks = person(
            "unemployment_insurance_insured_weeks_since_prior_benefit_year", period
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_average_weekly_wage_multiple * prior_aww.astype(
            np.float64
        )
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (
            (weeks >= p.min_requalifying_weeks)
            & (threshold_cents > 0)
            & (wage_cents >= threshold_cents)
        )
        return ~has_prior_benefit_year | has_requalified
