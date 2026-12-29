from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class ny_medicaid_excess_income_category(Variable):
    value_type = bool
    entity = Person
    label = "New York Medicaid Excess Income Program family category"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-3.3",
        # PDF pages 58-60,62-64,69-72,75-77
        "https://healthweb-back.health.ny.gov/regulations/state_plans/status/coverage/approved/docs/app_2023-10-23_spa_23-01.pdf#page=58",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/excess_income.htm",
    )

    def formula(person, period, parameters):
        year = period.this_year
        mn = parameters(period).gov.hhs.medicaid.eligibility.categories.medically_needy
        p = parameters(period).gov.states.ny.hhs.medicaid.medically_needy
        age = person("age_in_month", period)
        child = age < mn.categories.child.age_limit.NY
        psychiatric = (age < p.psychiatric_age_limit) & person(
            "ny_medicaid_excess_income_psychiatric_continuation", period
        )
        # The state permits a parent caring for a child under 21.
        caretaker = is_parent_of_any(person, year, child) | person(
            "is_medicaid_caretaker_of_dependent_child", year
        )
        pregnant = person("is_pregnant", year)
        return (mn.limit.income.fpg_rate.NY > 0) & (
            child | pregnant | caretaker | psychiatric
        )
