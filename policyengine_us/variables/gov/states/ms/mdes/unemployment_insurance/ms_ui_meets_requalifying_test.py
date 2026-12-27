from policyengine_us.model_api import *


class ms_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Mississippi UI requalifying test for a later benefit year"
    documentation = """
    The Miss. Code Ann. § 71-5-511(f) test for a later benefit year: "No
    individual may receive benefits in a benefit year unless, subsequent to
    the beginning of the next preceding benefit year during which he received
    benefits, he performed service in "employment" as defined in Section
    71-5-11, subsection I, and earned remuneration for such service in an
    amount equal to not less than eight (8) times his weekly benefit amount
    applicable to his next preceding benefit year."

    A claimant not paid in an earlier benefit year, the default, meets the
    test whatever the other inputs say. The amount multiplied is the earlier
    year's, not the new claim's. A claimant who was paid had a weekly benefit
    amount, so a prior amount of zero fails the test. Amounts are compared in
    whole cents. ms_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.MS
    reference = (
        "https://billstatus.ls.state.ms.us/documents/2023/html/SB/2800-2899/SB2810SG.htm",
        # Regulation 311.00, PDF page 24
        "https://www.sos.ms.gov/adminsearch/ACCode/00000185c.pdf#page=24",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * prior_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
