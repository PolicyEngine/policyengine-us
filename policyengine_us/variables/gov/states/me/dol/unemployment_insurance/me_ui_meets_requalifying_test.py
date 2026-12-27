from policyengine_us.model_api import *


class me_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Maine UI requalifying test for a later benefit year"
    documentation = """
    The 26 M.R.S. § 1192-A(2)(F) test for a later benefit year: "an individual
    may not receive benefits in a benefit year unless, subsequent to the
    beginning of the next preceding benefit year during which that individual
    received benefits, that individual performed services and earned
    remuneration for such services in an amount equal to or greater than 8
    times that individual's weekly benefit amount in employment by an employer
    in the benefit year being established."

    A claimant not paid in a prior benefit year, the default, meets the test
    whatever the other inputs say. The amount multiplied is the new claim's,
    without the dependents' allowance. Only covered work counts, so the test
    reads the insured-wages input and not the any-work one. Amounts are
    compared in whole cents. This test does not check base-period wages:
    me_ui_monetarily_eligible does. me_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1192-A.pdf#page=3"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        new_wba = person("me_ui_weekly_benefit_amount", period)
        pay = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * new_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100).astype(int)
        pay_cents = np.round(pay.astype(np.float64) * 100).astype(int)
        has_requalified = (threshold_cents > 0) & (pay_cents >= threshold_cents)
        return ~paid_in_prior_benefit_year | has_requalified
