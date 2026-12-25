from policyengine_us.model_api import *


class ri_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Rhode Island UI requalifying test for a later benefit year"
    documentation = """
    The R.I. Gen. Laws § 28-44-11(b)(2) test for a later benefit year: "no
    otherwise eligible individual who has received benefits in a preceding
    benefit year shall be eligible to receive benefits in a succeeding benefit
    year unless the individual, subsequent to the beginning of the preceding
    benefit year, has earned wages for performing services in employment for
    one or more employers subject to chapters 42 — 44 of this title amounting
    to at least eighty (80) times the minimum hourly wage as defined in
    chapter 12 of this title."

    A claimant not marked as paid in an earlier benefit year, the default,
    meets the test whatever the other inputs say. The model uses the general
    minimum wage on January 1 of the modeled year. The test reads neither
    year's weekly benefit amount, nor pay from work that is not covered.
    Amounts are compared in whole cents. ri_ui says what to enter, and which
    earlier year to use if the most recent one paid nothing.
    """
    definition_period = YEAR
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-12/28-12-3.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        required = p.requalifying_multiplier * p.minimum_wage
        required_cents = np.round(required * 100).astype(int)
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        return ~paid_in_prior_benefit_year | (wage_cents >= required_cents)
