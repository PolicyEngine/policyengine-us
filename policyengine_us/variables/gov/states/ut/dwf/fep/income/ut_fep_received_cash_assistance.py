from policyengine_us.model_api import *


class ut_fep_received_cash_assistance(Variable):
    value_type = bool
    entity = Person
    label = "Received a Utah DWS financial assistance payment in the month"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211"

    def formula(person, period, parameters):
        return person.filled_array(False)
