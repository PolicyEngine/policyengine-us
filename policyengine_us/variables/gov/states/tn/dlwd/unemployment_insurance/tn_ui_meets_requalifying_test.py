from policyengine_us.model_api import *


class tn_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Tennessee UI requalifying test for a later benefit year"
    documentation = """
    The Tenn. Code Ann. § 50-7-302(b)(1) test for a later benefit year. If the
    new claim's base-period wages "include wages paid prior to the
    establishment of a previous benefit year", there are no benefits "unless
    the claimant has been paid wages for insured work performed after the
    establishment of the previous benefit year equal to at least five (5) times
    the claimant's weekly benefit amount in the claimant's preceding benefit
    year".

    The test applies whether or not the earlier year paid anything. A claimant
    with no earlier benefit year marked, the default, meets it whatever the
    other inputs say. The model can't see whether base-period wages were paid
    before the earlier year began, so leave that year unmarked if none were;
    tn_ui explains how. The amount multiplied is the earlier year's, not the
    new claim's. An earlier benefit year had a weekly benefit amount, so a
    prior amount of zero fails the test. Wages are compared in whole cents.
    """
    definition_period = YEAR
    defined_for = StateCode.TN
    reference = (
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2026/TNCodeBill_Volume2_2026.pdf#page=36",
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=295",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.tn.dlwd.unemployment_insurance.eligibility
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
