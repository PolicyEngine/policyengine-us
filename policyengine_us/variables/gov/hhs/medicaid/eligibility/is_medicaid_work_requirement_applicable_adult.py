from policyengine_us.model_api import *


class is_medicaid_work_requirement_applicable_adult(Variable):
    value_type = bool
    entity = Person
    label = "Adult subject to Medicaid work requirements"
    definition_period = YEAR
    reference = (
        "https://www.congress.gov/bill/119th-congress/house-bill/1/text",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib12082025.pdf",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/smd26006.pdf",
    )
    documentation = (
        "In a year in which a state delays denials and coverage losses for "
        "part of the year, the annual result treats its adults as not subject "
        "to the requirement."
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        applicable_category = (category == category.possible_values.ADULT) | (
            category == category.possible_values.SECTION_1115_MEC_ADULT
        )
        # While a state delays denials and coverage losses, falling short of
        # the requirement does not end eligibility.
        p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
        state = person.household("state_code", period)
        state_delays = p.delayed_enforcement_start_month[state] > 0
        return applicable_category & ~state_delays
