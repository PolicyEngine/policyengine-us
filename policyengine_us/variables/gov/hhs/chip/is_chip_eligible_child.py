from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class is_chip_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Child eligible for CHIP"
    documentation = (
        "Determines if a child is eligible for the Children's Health Insurance Program"
    )
    definition_period = YEAR
    reference = (
        "https://www.ssa.gov/OP_Home/ssact/title21/2110.htm",
        "https://www.medicaid.gov/medicaid/national-medicaid-chip-program-information/medicaid-childrens-health-insurance-program-basic-health-program-eligibility-levels",
        "https://www.healthcare.gov/medicaid-chip/childrens-health-insurance-program/",
        "https://uscode.house.gov/us/usc/t8/s1611/#a",
        "https://uscode.house.gov/us/usc/t8/s1641/#b",
        "https://www.ecfr.gov/current/title-45/section-155.20",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho-12-002.pdf",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=28",
    )

    def formula(person, period, parameters):
        medicaid_eligible = person("is_medicaid_eligible", period)
        return (
            eligible_for_child_chip_except_medicaid(person, period, parameters)
            & ~medicaid_eligible
        )


def eligible_for_child_chip_except_medicaid(
    person, period, parameters, *, ignore_inferred_enrollment=False
):
    # Get state code
    state_code = person.household("state_code", period)

    # Check age eligibility
    age = person("age", period)
    p = parameters(period).gov.hhs.chip.child

    is_age_eligible = age < p.max_age

    # Check if state offers CHIP program for children
    income_limit = p.income_limit[state_code]
    state_has_chip = income_limit > 0

    # Check immigration status eligibility
    immigration_eligible = person("is_chip_immigration_status_eligible", period)

    # Check if family income is below CHIP threshold
    income_eligible = medicaid_income_eligible(
        person, period, parameters, income_limit, chip=True
    )
    # For New York's additional state-funded statuses, the modeled
    # enrollment ceiling applies before rounding up to a monthly dollar.
    ny_state_funded = person("is_ny_chip_state_funded_immigration_status", period)
    income_level = person("chip_income_level", period)
    income_eligible = income_eligible & (
        ~ny_state_funded | (income_level <= income_limit.astype(income_level.dtype))
    )

    coverage = "has_chip_disqualifying_health_coverage"
    # Without Medicaid eligibility, enrollment inferred from it also drops
    # out of the CHIP coverage test. Keep all supplied coverage.
    if (
        ignore_inferred_enrollment
        and not has_input_for_period(person.simulation, coverage, period)
        and not has_input_for_period(person.simulation, "medicaid_enrolled", period)
    ):
        sources = parameters(period).gov.hhs.chip.disqualifying_health_coverage
        other_sources = [source for source in sources if source != "medicaid_enrolled"]
        has_disqualifying_coverage = add(person, period, other_sources) > 0
    else:
        has_disqualifying_coverage = person(coverage, period)

    return (
        is_age_eligible
        & state_has_chip
        & immigration_eligible
        & income_eligible
        & ~has_disqualifying_coverage
    )
