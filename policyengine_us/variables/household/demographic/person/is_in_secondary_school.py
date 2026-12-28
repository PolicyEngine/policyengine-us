from policyengine_us.model_api import *


class is_in_secondary_school(Variable):
    value_type = bool
    entity = Person
    label = "Is in secondary school (or in an equivalent level of training)"
    documentation = (
        "Whether the person attends secondary school. Some programs also ask for "
        "full-time attendance. The model takes only ages 5 to 17 as full-time "
        "pupils, so for a pupil of 18 enter is_full_time_student too. An entry "
        "of is_full_time_student for one person sets everybody without an entry "
        "to false, so enter it for each person."
    )
    definition_period = YEAR
