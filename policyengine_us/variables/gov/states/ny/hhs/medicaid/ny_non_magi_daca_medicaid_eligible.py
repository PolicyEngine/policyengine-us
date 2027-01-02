from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.basic_health_program._income import (
    income_exceeds,
)


def medicaid_enrollment_for_wic_and_lifeline(person, period):
    """Preserve reported enrollment while NY state-only participation is unresolved."""
    year = period.this_year
    enrolled = person("medicaid_enrolled", year)
    if has_input_for_period(person.simulation, "medicaid_enrolled", year):
        return enrolled
    return enrolled & ~person("ny_non_magi_daca_medicaid_eligible", year)


class ny_non_magi_daca_medicaid_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for New York state-funded non-MAGI Medicaid as a DACA recipient"
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        # PDF pages 24-25
        "https://www.cms.gov/files/document/ny-1332-waiver_updated-application12182023.pdf#page=24",
    )
    documentation = """
    New York’s December 18, 2023 waiver application (pp. 24–25) quotes
    § 366(1)(g) for DACA recipients "who are MAGI eligible pursuant to
    paragraph (b)" and proposes moving "all existing and new DACA
    income-eligible applicants into the Essential Plan assuming they meet
    the other criteria". For blind or disabled adults under § 366(1)(c)(2),
    giving the plan priority within its income limit follows the state’s
    proposal. The statute directs only the MAGI group to the plan.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid
        bhp = parameters(period).gov.hhs.basic_health_program.eligibility
        status = person("immigration_status", period)
        age = person("age", period)
        left_out = (status == status.possible_values.DACA) & (
            p.daca_in_essential_plan.calc(age).astype(bool)
        )
        category = person("medicaid_category", period)
        non_magi = np.isin(category.decode_to_str(), p.non_magi_categories)

        # Both full BHP and CHIP eligibility depend on Medicaid eligibility.
        # Check only the independent plan conditions for these adults.
        limit = where(
            "NY" in bhp.expanded_income_limit_states,
            bhp.expanded_income_limit,
            bhp.income_limit,
        )
        # The tax family under 42 CFR 600.5 can differ from Medicaid's
        # household, for example when spouses file separate returns.
        (above_plan_limit,) = income_exceeds(
            person, period, parameters, limit, same_size_only=True
        )
        above_both = (
            person("medicaid_income_level", period) > limit
        ) & above_plan_limit
        other_coverage = person("is_medicare_eligible", period) | person(
            "has_esi", period
        )
        return left_out & non_magi & (above_both | other_coverage)
