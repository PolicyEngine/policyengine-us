from policyengine_us.model_api import *


class md_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Maryland UI requalifying test for a later benefit year"
    documentation = """
    The Md. Code, Lab. & Empl. § 8-910 test for a later benefit year: "Except
    as provided in Subtitle 11 of this title, an individual who has received
    benefits in a benefit year is not eligible for benefits in a subsequent
    benefit year unless, after the beginning of the first benefit year, the
    individual earns wages for covered employment under this title that equal
    at least 10 times the weekly benefit amount for the subsequent benefit
    year."

    A claimant not paid in a prior benefit year, the default, meets the test
    whatever the other inputs say. The amount multiplied is the new claim's,
    without the dependents' allowance, so a claimant who was paid and fails
    the base-period wage tests, and so has no new weekly benefit amount, fails
    here too. Amounts are compared in whole cents. md_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-910.pdf#page=1",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.02.17",
    )

    def formula_2012_03_04(person, period, parameters):
        p = parameters(period).gov.states.md.labor.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        new_wba = person("md_ui_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        threshold = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
