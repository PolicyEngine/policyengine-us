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
        "For each of the four preceding months, RECEIVED or NOT_RECEIVED "
        "decides for this person. A blank counts as paid if the family reports "
        "receives_tanf or is_tanf_enrolled for that month or at any time this "
        "year through the test month. A model payment also counts within this "
        "year. For a blank in the prior year, this person's RECEIVED this year "
        "through the test month also counts. Use the same months for all "
        "families because monthly entries can displace another family's annual "
        "entry from that month on."
    )
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211"

    def formula(person, period, parameters):
        return person.filled_array(UTFEPPaymentReceipt.NOT_STATED)
