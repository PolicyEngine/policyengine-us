from policyengine_us.model_api import *


class ga_school_meal_lunch_copay_covered(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Georgia school waives this student's reduced-price lunch copay"
    documentation = (
        "Set to true when the student's Georgia school charges eligible "
        "reduced-price students nothing for lunch in the school year in "
        "effect on January 1. The default represents unconfirmed coverage."
    )
