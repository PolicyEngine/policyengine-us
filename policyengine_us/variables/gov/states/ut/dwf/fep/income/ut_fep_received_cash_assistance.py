from policyengine_us.model_api import *


class UTFEPPaymentReceipt(Enum):
    NOT_STATED = "Not stated"
    RECEIVED = "Received a payment for the month"
    NOT_RECEIVED = "Received no payment for the month"


class ut_fep_received_cash_assistance(Variable):
    value_type = Enum
    possible_values = UTFEPPaymentReceipt
    default_value = UTFEPPaymentReceipt.NOT_STATED
    entity = Person
    label = "Received a Utah DWS financial assistance payment in the month"
    documentation = (
        "The second income test looks at the four months before. Without an entry, "
        "reported TANF receipt (receives_tanf) counts, and "
        "a month of the same year counts if the model itself pays the family for "
        "it, and a month of the year before counts as unpaid. So for a family that "
        "was paid at the end of the year before, enter those months."
    )
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211"

    def formula(person, period, parameters):
        return person.filled_array(UTFEPPaymentReceipt.NOT_STATED)
