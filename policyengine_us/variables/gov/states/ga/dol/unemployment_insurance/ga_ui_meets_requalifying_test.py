from policyengine_us.model_api import *


class ga_ui_meets_requalifying_test(Variable):
    documentation = """
    The O.C.G.A. § 34-8-193(g) test for a later benefit year: "Between the
    filing of one benefit year claim and the filing of another benefit year
    claim, an individual must have performed services in bona fide employment
    and earned insured wages for such services. These wages for insured work
    must equal or exceed ten times the weekly benefit amount of the new claim
    in order to establish entitlement."

    The model applies the test whether or not the earlier year paid anything.
    A claimant with no earlier benefit year, the default, meets it whatever the
    other inputs say. The amount multiplied is the new claim's, so a claimant
    with an earlier year who fails the base-period tests, and so has no new
    weekly benefit amount, fails here too. The test reads neither the earlier
    year's weekly benefit amount nor pay from work that is not insured. Amounts
    are compared in whole cents. ga_ui says what to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the Georgia UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.GA
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=71"

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ga.dol.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        new_wba = person("ga_ui_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~has_prior_benefit_year | has_requalified
