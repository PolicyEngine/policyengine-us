from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._age_limit import (
    is_under_age_limit,
)


class ms_tanf_meets_child_age_limit(Variable):
    value_type = bool
    entity = Person
    label = "Under the Mississippi TANF age limit for a dependent child"
    documentation = (
        "Under 18 on at least one day of the month, in school or not. For a "
        "child who turns 18 during the year, enter social_security_birth_month "
        "to keep the child in the case through that month. Without it, a child "
        "whose age is 18 is past the limit."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    # PDF pages 154, 239
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=239"

    def formula(person, period, parameters):
        limit = parameters(period).gov.states.ms.dhs.tanf.child_age_limit
        return is_under_age_limit(person, period, limit)
