from policyengine_us.model_api import *


class il_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Illinois UI requalifying test for a later benefit year"
    documentation = """
    The 820 ILCS 405/607(B) test for a later benefit year: "An individual shall
    be ineligible for benefits for any week in a benefit year which begins on
    or after January 1, 1972, unless, subsequent to the beginning of his
    immediately preceding benefit year with respect to which benefits were paid
    to him, he performed bona fide work and earned remuneration for such work
    equal to at least 3 times his current weekly benefit amount."

    A claimant not paid in a prior benefit year, the default, meets the test
    whatever the other inputs say. The amount multiplied is the new claim's,
    without the dependents' allowance, so a claimant who was paid and fails the
    base-period test, and so has no new weekly benefit amount, fails here too.
    Pay from any genuine work counts, so the test reads the larger of the
    insured-wages and any-work inputs. Amounts are compared in whole cents.
    il_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K607.html"

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        new_wba = person("il_ui_weekly_benefit_amount", period)
        # The any-work input includes insured wages. The larger of the two also
        # covers a claimant who entered insured wages alone.
        pay = max_(
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
        )
        threshold = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        pay_cents = np.round(pay.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (pay_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
