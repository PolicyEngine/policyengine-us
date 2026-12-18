from policyengine_us.model_api import *


class ga_school_meal_breakfast_copay_covered(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Georgia school waives this student's reduced-price breakfast copay"
    documentation = (
        "Set to true when the student's Georgia school charges eligible "
        "reduced-price students nothing for breakfast in the school year in "
        "effect on January 1. The default represents unconfirmed coverage."
    )
