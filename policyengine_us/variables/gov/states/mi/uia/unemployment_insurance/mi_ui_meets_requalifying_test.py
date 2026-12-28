from policyengine_us.model_api import *


class mi_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Michigan UI requalifying test for a later benefit year"
    documentation = """
    The MCL 421.46(c) test for a later benefit year: "A benefit year shall not
    be established unless, after the beginning of the immediately preceding
    benefit year during which the individual received benefits, the individual
    worked and received remuneration in an amount equal to at least 5 times the
    individual's most recent state weekly benefit rate in effect during the
    individual's immediately preceding benefit year."

    A claimant not paid in the prior benefit year, the default, meets the test
    whatever the other inputs say. A claimant who was paid in it had a weekly
    benefit rate, so a prior rate of zero fails the test. Pay from any work
    counts, so the test reads the larger of the insured-wages and any-work
    inputs. Amounts are compared in whole cents. mi_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-46",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-44",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mi.uia.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        # The any-work input includes insured wages. The larger of the two also
        # covers a claimant who entered insured wages alone.
        pay = max_(
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * prior_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100)
        pay_cents = np.round(pay.astype(np.float64) * 100)
        has_requalified = (threshold_cents > 0) & (pay_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
