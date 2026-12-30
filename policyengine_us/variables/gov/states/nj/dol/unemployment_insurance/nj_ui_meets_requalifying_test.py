from policyengine_us.model_api import *


class nj_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the New Jersey UI requalifying test for a later benefit year"
    documentation = """
    The N.J.S.A. 43:21-4(e)(6) test for a later benefit year. "The individual
    applying for benefits in any successive benefit year has earned at least
    six times his previous weekly benefit amount and has had four weeks of
    employment since the beginning of the immediately preceding benefit year."

    Both parts are needed: six times the previous amount, and four weeks. The
    test applies whether or not the earlier year paid anything. A claimant with
    no earlier benefit year, the default, meets it whatever the other inputs
    say. The amount multiplied is the earlier year's, not the new claim's. An
    earlier benefit year had a weekly benefit rate, so a previous amount of
    zero fails the test. Pay is compared in whole cents.

    The model counts pay from covered jobs only. nj_ui says why that is a
    choice, and what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=18",
        "https://nj.gov/labor/myunemployment/assets/pdfs/PR-94.pdf#page=29",
        "https://nj.gov/labor/myunemployment/before/about/calculator",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        weeks = person(
            "unemployment_insurance_insured_weeks_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * prior_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        earned_enough = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        worked_enough = weeks >= p.requalifying_weeks
        return ~has_prior_benefit_year | (earned_enough & worked_enough)
