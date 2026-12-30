from policyengine_us.model_api import *


class ma_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Massachusetts UI requalifying test for a later benefit year"
    documentation = """
    The M.G.L. c. 151A, § 31 test for a later benefit year: "No individual may
    receive benefits in a subsequent benefit year unless, since the beginning
    of the previous benefit year during which he received benefits, he
    performed service for an employer subject to this chapter and has been
    paid wages for such service of not less than three times his weekly
    benefit rate for said previous benefit year."

    A claimant not paid in a prior benefit year, the default, meets the test
    whatever the other inputs say, and so does one whose earlier year paid
    nothing. A claimant who was paid had a weekly benefit rate, so a prior
    rate of zero fails the test. Wages are compared in whole cents. ma_ui says
    what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section31"

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ma.dua.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * prior_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100)
        wage_cents = np.round(wages.astype(np.float64) * 100)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
