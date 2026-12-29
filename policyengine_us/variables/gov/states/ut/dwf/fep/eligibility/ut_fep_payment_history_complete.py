from policyengine_us.model_api import *


class ut_fep_payment_history_complete(Variable):
    value_type = bool
    entity = Person
    label = "Prior Utah FEP payment history is complete for this worker"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=126"
    defined_for = StateCode.UT
    documentation = (
        "Mark true in the test month if all Utah FEP payments for this person "
        "in the preceding four calendar months are reported, including when "
        "there were none. A reported payment suffices even if other months "
        "are unknown. Leave false if the history is incomplete."
    )

    def formula(person, period, parameters):
        # Each test month covers a different four-month window.
        return person.filled_array(False)
