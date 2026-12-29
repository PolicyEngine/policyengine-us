from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class nd_ccap_child_in_care(Variable):
    value_type = bool
    entity = Person
    label = "North Dakota CCAP person attends child care"
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_100_05.htm"

    def formula(person, period, parameters):
        # Reported care days or hours establish participation independently
        # of the missing-hours pricing fallback.
        year = period.this_year
        scheduled = (
            (person("childcare_hours_per_week", year) > 0)
            | (person("childcare_hours_per_day", year) > 0)
            | (person("childcare_attending_days_per_month", year) > 0)
            | (person("childcare_days_per_week", year) > 0)
        )
        if period.start.year < 2026:
            return scheduled
        # 400-28-100-05. A child-specific bill also establishes care.
        # Exclude computed shares and family payments entered on a parent.
        name = "pre_subsidy_childcare_expenses"
        billed = reported(person, name, year) & (person(name, year) > 0)
        p = parameters(period).gov.states.nd.dhs.ccap.eligibility
        recipient = (person("age", year) < p.disabled_child_age_limit) & ~person(
            "is_parent", year
        )
        return scheduled | (billed & recipient)
