from policyengine_us.model_api import *


class ri_works_expects_to_finish_secondary_school_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Expected to complete secondary school or equivalent training before age 19"
    documentation = (
        "Rhode Island Works used this condition for 18-year-olds before "
        "the 2021 statutory amendment. Assume timely completion if unknown."
    )
    definition_period = MONTH
    default_value = True
    reference = (
        "https://webserver.rilegislature.gov/PublicLaws/law08/law08100-16.htm",
        "https://webserver.rilegislature.gov/PublicLaws/law21/law21162-13.htm",
    )
    defined_for = StateCode.RI
