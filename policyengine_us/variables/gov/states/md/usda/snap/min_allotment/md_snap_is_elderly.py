from policyengine_us.model_api import *


class md_snap_is_elderly(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Is an elderly person for Maryland SNAP minimum allotment"
    defined_for = StateCode.MD

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.usda.snap.min_allotment
        # The same age that decides SNAP membership: the monthly age if one was
        # entered, the yearly age otherwise.
        return person("age_in_month", period) >= p.age_threshold
