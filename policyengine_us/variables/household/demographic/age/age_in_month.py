from policyengine_us.model_api import *


class age_in_month(Variable):
    value_type = float
    entity = Person
    label = "Age in the month"
    documentation = (
        "The person's monthly_age if someone entered one for the month, and "
        "their yearly age otherwise. Once anyone has a monthly_age for a month, "
        "it reads 0 for everyone without one, so rules should read this instead."
    )
    unit = "year"
    definition_period = MONTH

    def formula(person, period, parameters):
        monthly_age = person("monthly_age", period)
        # The marker tells a newborn's entered 0 from a missing monthly age.
        entered = person("medicaid_ltss_monthly_age_explicit_marker", period)
        yearly_age = person("age", period.this_year)
        return where((monthly_age > 0) | entered, monthly_age, yearly_age)
