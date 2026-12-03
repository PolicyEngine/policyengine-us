from policyengine_us.model_api import *


class monthly_age(Variable):
    value_type = float
    entity = Person
    label = "Monthly age"
    definition_period = MONTH

    def formula(person, period, parameters):
        # We divide annual variables by 12 when bringing them down to a month.
        # This reverses that to preserve the true age.
        yearly_age = person("age", period)
        return where(
            person("has_reported_monthly_age", period),
            person("reported_monthly_age", period),
            yearly_age * MONTHS_IN_YEAR,
        )
