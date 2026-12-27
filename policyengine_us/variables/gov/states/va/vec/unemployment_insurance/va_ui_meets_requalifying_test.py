from policyengine_us.model_api import *


class va_ui_meets_requalifying_test(Variable):
    documentation = """
    The work test for a later benefit year. Va. Code § 60.2-614 pays no
    benefits in a benefit year "unless, subsequent to the beginning of the
    immediately preceding benefit year during which he received benefits," the
    claimant "performed service for an employer as defined in § 60.2-210 for
    remuneration (i) during thirty days, whether or not such days were
    consecutive, or (ii) for 240 hours, and subsequently became totally or
    partially separated from such employment."

    A claimant not marked as paid in an earlier Virginia benefit year, the
    default, meets the test whatever the other inputs say. One marked as paid
    needs either count, with one employer, and the separation from that
    employer. The test has no wage amount. va_ui says what to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the Virginia UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-614/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-210/",
        # PDF pages 51 (one employer, days) and 84 (hours, on § 60.2-618)
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=51",
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=84",
        "https://vec.virginia.gov/your-unemployment-benefit-rights-and-responsibilities",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.va.vec.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        days = person(
            "va_ui_days_worked_for_one_employer_since_prior_benefit_year", period
        )
        hours = person(
            "va_ui_hours_worked_for_one_employer_since_prior_benefit_year", period
        )
        separated = person("va_ui_separated_from_requalifying_employer", period)
        worked_enough = (days >= p.requalifying_days) | (hours >= p.requalifying_hours)
        return ~paid_in_prior_benefit_year | (worked_enough & separated)
