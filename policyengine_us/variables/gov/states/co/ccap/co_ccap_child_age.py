from policyengine_us.model_api import *


class co_ccap_child_age(Variable):
    value_type = float
    entity = Person
    unit = "year"
    definition_period = MONTH
    label = "Age in the month for the Colorado Child Care Assistance Program"
    documentation = (
        "The person's monthly age in years, or the annual age where the "
        "monthly age is zero. When a situation reports a monthly age for one "
        "person, Core fills the others' with zero, which would put an older "
        "child in the infant rate band."
    )
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        monthly_age = person("monthly_age", period)
        return where(monthly_age > 0, monthly_age, person("age", period.this_year))
