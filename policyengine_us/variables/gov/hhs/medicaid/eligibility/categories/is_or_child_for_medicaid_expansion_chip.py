from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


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
        "https://www.oregon.gov/oha/HSD/OHP/Policies/200-1360-030124.pdf#page=3",
    )

    def formula_2024(person, period, parameters):
        p = parameters(period).gov.states["or"].oha.medicaid.expansion_chip
        age = person("age", period)
        size = person("medicaid_household_size", period)
        state_group = person.household("state_group_str", period)
        annual_fpg = fpg(size, state_group, period, parameters)
        additional_fpg = parameters(period).gov.hhs.fpg.additional_person[state_group]
        # OAR 410-200-0315 rounds the last listed monthly limit and the
        # additional-person amount separately before adding them.
        extra_people = max_(size - p.max_household_size, 0)
        listed_fpg = annual_fpg - extra_people * additional_fpg
        monthly_rate = p.income_limit / MONTHS_IN_YEAR
        listed_limit = np.ceil(np.round(listed_fpg * monthly_rate, 2))
        increment = np.ceil(np.round(additional_fpg * monthly_rate, 2))
        monthly_limit = listed_limit + extra_people * increment
        income_eligible = medicaid_income_eligible(
            person, period, parameters, monthly_limit * MONTHS_IN_YEAR / annual_fpg
        )
        # Healthier Oregon checks federal eligibility after Medicaid assigns a category.
        immigration_eligible = person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        # Modeled Medicaid enrollment depends on this pathway. Reported
        # Medicaid can also include a child's current expansion CHIP coverage.
        uninsured = add(person, period, p.disqualifying_health_coverage) == 0
        return (age < p.max_age) & income_eligible & immigration_eligible & uninsured
