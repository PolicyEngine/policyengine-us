from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class is_or_child_for_medicaid_expansion_chip(Variable):
    value_type = bool
    entity = Person
    label = "Meets Oregon Medicaid expansion CHIP child criteria"
    documentation = (
        "Uses existing health coverage indicators to test uninsurance. "
        "OAR 410-200-0410(3)(c) exempts coverage that is inaccessible because "
        "of travel distance, travel time, or risk of harm. The model lacks "
        "inputs for these exceptions."
    )
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        "https://www.medicaid.gov/medicaid/spa/downloads/OR-24-0006.pdf#page=11",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=270080",
    )

    def formula_2024(person, period, parameters):
        p = parameters(period).gov.states["or"].oha.medicaid.expansion_chip
        age = person("age", period)
        income_eligible = medicaid_income_eligible(
            person, period, parameters, p.income_limit
        )
        # Federal immigration eligibility keeps state-funded Healthier Oregon
        # separate. Medicaid category precedence handles mandatory coverage.
        immigration_eligible = person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        # Modeled Medicaid enrollment depends on this pathway. Reported
        # Medicaid can also include a child's current expansion CHIP coverage.
        uninsured = add(person, period, p.disqualifying_health_coverage) == 0
        return (age < p.max_age) & income_eligible & immigration_eligible & uninsured
