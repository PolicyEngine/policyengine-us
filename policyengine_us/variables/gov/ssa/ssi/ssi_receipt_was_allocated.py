from policyengine_us.model_api import *


class ssi_receipt_was_allocated(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for SSI receipt reported on an annual basis"
    definition_period = MONTH
    hidden_input = True
    documentation = (
        "A positive receives_ssi flag copied from an annual report establishes "
        "receipt in the year but does not date it for Extra Help carryover."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/423.773#c_2"
