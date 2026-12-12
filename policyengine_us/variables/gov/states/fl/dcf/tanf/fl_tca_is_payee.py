from policyengine_us.model_api import *


class fl_tca_is_payee(Variable):
    value_type = bool
    entity = Person
    label = "Is the Florida TCA parent or relative payee"
    definition_period = MONTH
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=30"
    documentation = (
        "Set to the person's actual role for the month when known, including "
        "relative payees and teen parents whose own payee is another person. "
        "By default, a parent living with their own child is treated as a payee."
    )

    def formula(person, period, parameters):
        return person("own_children_in_household", period.this_year) > 0
