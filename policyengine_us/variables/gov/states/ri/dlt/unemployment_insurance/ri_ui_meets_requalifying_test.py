from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import meets_at_start
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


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
    minimum wage at the benefit year start (January 1 by default).
    The test reads neither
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
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = whole_cents(
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            )
        )

        def meets_requirement(tree, undated):
            ui = tree.gov.states.ri.dlt.unemployment_insurance
            p = ui.eligibility
            return reaches_multiple(
                wages, p.requalifying_multiplier, whole_cents(p.minimum_wage)
            )

        return ~paid_in_prior_benefit_year | meets_at_start(
            person, period, parameters, "2025-01-01", meets_requirement
        )
