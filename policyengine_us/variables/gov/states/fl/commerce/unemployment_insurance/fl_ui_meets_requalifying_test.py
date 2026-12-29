from policyengine_us.model_api import *


class fl_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Florida UI requalifying test for a later benefit year"
    documentation = """
    The Fla. Stat. § 443.091(2) test for a later benefit year: "An individual
    may not receive benefits in a benefit year unless, after the beginning of
    the next preceding benefit year during which she or he received benefits,
    she or he performed service, regardless of whether in employment as defined
    in s. 443.036, and earned remuneration for that service of at least 3 times
    her or his weekly benefit amount as determined for her or his current
    benefit year."

    A claimant not paid in a prior benefit year, the default, meets the test
    whatever the other inputs say. The amount multiplied is the new claim's, so
    a claimant who was paid and fails the base-period tests, and so has no new
    weekly benefit amount, fails here too. Pay from any work counts, so the
    test reads the larger of the insured-wages and any-work inputs. Amounts are
    compared in whole cents. fl_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.FL
    reference = "https://www.flsenate.gov/Laws/Statutes/2026/443.091"

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.states.fl.commerce.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        new_wba = person("fl_ui_weekly_benefit_amount", period)
        # The any-work input includes insured wages. The larger of the two also
        # covers a claimant who entered insured wages alone.
        pay = max_(
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100)
        pay_cents = np.round(pay.astype(np.float64) * 100)
        has_requalified = (threshold_cents > 0) & (pay_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
