from policyengine_us.model_api import *


class sc_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the South Carolina UI requalifying test for a later benefit year"
    documentation = """
    The S.C. Code § 41-35-50 test for a later benefit year. A claimant can't be
    paid "unless, subsequent to the beginning of the next preceding benefit
    year during which he received benefits, he performed "insured work" as
    defined in Section 41-27-300 and earned wages in the employ of a single
    employer in an amount equal to not less than eight times the weekly benefit
    amount established for the individual in the preceding benefit year".

    One employer must have paid the whole amount. In
    unemployment_insurance_insured_wages_since_prior_benefit_year, enter only
    the covered pay from the employer that paid the most since that year began,
    not the sum for all employers. sc_ui says which pay counts.

    A claimant not paid in an earlier benefit year, the default, meets the test
    whatever the other inputs say. The amount multiplied is the earlier year's,
    not the new claim's. A paid year had a weekly benefit amount, so a prior
    amount of zero fails the test. Wages are compared in whole cents.
    """
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/code/t41c035.php",
        "https://www.scstatehouse.gov/code/t41c027.php",
        # S.C. Code Regs. 47-35(B)
        "https://www.scstatehouse.gov/coderegs/Chapter%2047.pdf#page=20",
        "https://dew.sc.gov/sites/dew/files/Documents/ClaimantHandbook_Asof9.3.2025.pdf#page=25",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        # The pay of one employer, as sc_ui tells users to enter it.
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * prior_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
