from policyengine_us.model_api import *


class ia_ui_meets_requalifying_test(Variable):
    """The Iowa Code § 96.4(4)(c) test for a later benefit year: a claimant
    who "has drawn benefits in any benefit year" must "during or subsequent to
    that year, work in and be paid wages for insured work totaling at least
    eight times the individual's weekly benefit amount, as a condition to
    receive benefits in the next benefit year". Rule 871-24.23(4) measures the
    amount by "the claimant's weekly benefit amount from the previous benefit
    year".

    A claimant not paid in the prior benefit year, the default, meets the test
    whatever the other inputs say. A claimant who was paid in it had a weekly
    benefit amount, so a prior amount of zero fails the test. Wages are
    compared in whole cents. ia_ui says which wages to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the Iowa UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/96.4.pdf",
        "https://www.legis.iowa.gov/docs/iac/rule/01-08-2025.871.24.23.pdf",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.iwd.unemployment_insurance.eligibility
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
