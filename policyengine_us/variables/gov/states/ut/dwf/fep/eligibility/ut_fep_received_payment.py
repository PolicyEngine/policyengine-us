from policyengine_us.model_api import *


class ut_fep_received_payment(Variable):
    value_type = bool
    entity = Person
    label = "Received a Utah Family Employment Program payment this month"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=126"
    documentation = (
        "Report actual Utah FEP receipt for this person in the payment month. "
        "True counts like RECEIVED in ut_fep_received_cash_assistance. False "
        "or blank means no payment reported. To confirm the absence of "
        "payments, mark ut_fep_payment_history_complete in the test month."
    )

    def formula(person, period, parameters):
        # A payment is an event. Never carry it into a later, unreported month.
        return person.filled_array(False)
