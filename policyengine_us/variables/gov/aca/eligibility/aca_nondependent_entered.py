from policyengine_us.model_api import *


class aca_nondependent_entered(Variable):
    value_type = bool
    entity = Person
    label = "Explicitly entered as a nondependent for ACA income"
    definition_period = YEAR
    documentation = (
        "Records a supplied false is_tax_unit_dependent answer, "
        "before missing entries are filled. Applies only to the year entered."
    )

    def formula(person, period, parameters):
        return False
