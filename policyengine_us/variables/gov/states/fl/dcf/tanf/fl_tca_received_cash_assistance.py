from policyengine_us.model_api import *


class fl_tca_received_cash_assistance(Variable):
    value_type = bool
    entity = Person
    label = "Received Florida Temporary Cash Assistance"
    definition_period = MONTH
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=28"
    documentation = (
        "Whether this person was eligible for and received regular Florida "
        "Temporary Cash Assistance in the month. Excludes up-front diversion "
        "payments and TANF from other states."
    )

    def formula(person, period, parameters):
        # Without a formula, an entry would carry over to later months.
        return person.filled_array(False)
