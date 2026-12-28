from policyengine_us.model_api import *


class az_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Arizona UI requalifying test for a later benefit year"
    documentation = """
    The A.R.S. § 23-771(A)(7) test for a later benefit year. "Following the
    beginning date of a benefit year established under this chapter or the
    unemployment compensation law of any other state and before the effective
    date of a subsequent benefit year under this chapter", the claimant must
    have "performed services whether or not in employment as defined in section
    23-615 for which wages were payable in an amount equal to or in excess of
    eight times the weekly benefit amount for which the individual is otherwise
    qualified under section 23-779."

    The test applies whether or not the earlier year paid anything. A claimant
    with no earlier benefit year, the default, meets it whatever the other
    inputs say. The amount multiplied is the new claim's, so a claimant with an
    earlier year and no weekly benefit amount fails. Wages from uninsured work
    count, so the test reads the larger of the insured-wages and any-work
    inputs. Wages are compared in whole cents. az_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/23/00771.htm",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R6-3-1810",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.az.des.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        new_wba = person("az_ui_weekly_benefit_amount", period)
        # The any-work input includes insured wages. The larger of the two also
        # covers a claimant who entered insured wages alone.
        wages = max_(
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100)
        wage_cents = np.round(wages.astype(np.float64) * 100)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~has_prior_benefit_year | has_requalified
