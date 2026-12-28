from policyengine_us.model_api import *


class is_in_secondary_school(Variable):
    value_type = bool
    entity = Person
    label = "Is in secondary school (or in an equivalent level of training)"
    definition_period = YEAR
    documentation = (
        "The model assumes full-time school attendance for ages 5 through 17. "
        "For an 18-year-old in a program requiring full-time secondary school, "
        "enter both is_in_secondary_school and is_full_time_student. Enter "
        "is_full_time_student for each person because once supplied for anyone, "
        "it defaults to false for everyone without an entry."
    )
