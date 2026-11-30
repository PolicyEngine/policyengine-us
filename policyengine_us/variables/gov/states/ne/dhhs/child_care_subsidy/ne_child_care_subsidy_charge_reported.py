from policyengine_us.model_api import *


class ne_child_care_subsidy_charge_reported(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Individual charge reported for Nebraska Child Care Subsidy"
