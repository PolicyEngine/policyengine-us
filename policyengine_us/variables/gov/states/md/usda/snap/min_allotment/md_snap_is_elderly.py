from policyengine_us.model_api import *


class md_snap_is_elderly(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Is an elderly person for Maryland SNAP minimum allotment"
    defined_for = StateCode.MD

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.usda.snap.min_allotment
        # When only some people have a monthly age, Core gives the others 0.
        monthly_age = person("monthly_age", period)
        yearly_age = person("age", period.this_year)
        age = where(monthly_age > 0, monthly_age, yearly_age)
        return age >= p.age_threshold
