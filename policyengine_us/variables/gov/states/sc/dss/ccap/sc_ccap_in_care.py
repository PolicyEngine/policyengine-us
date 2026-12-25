from policyengine_us.model_api import *


class sc_ccap_in_care(Variable):
    value_type = bool
    entity = Person
    label = "Has a reported or protected South Carolina CCAP care schedule"
    definition_period = MONTH
    defined_for = StateCode.SC

    def formula(person, period, parameters):
        year = period.this_year
        return (
            (person("childcare_hours_per_week", year) > 0)
            | (person("childcare_hours_per_day", year) > 0)
            | (person("childcare_days_per_week", year) > 0)
            | (person("childcare_attending_days_per_month", year) > 0)
            | (person("sc_ccap_protected_care_hours", period) > 0)
        )
