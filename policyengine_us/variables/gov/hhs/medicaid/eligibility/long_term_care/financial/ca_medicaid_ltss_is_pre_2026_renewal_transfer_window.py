from policyengine_us.model_api import *


class ca_medicaid_ltss_is_pre_2026_renewal_transfer_window(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "California Medi-Cal LTSS pre-2026 renewal transfer window"
    documentation = (
        "Whether an otherwise eligible pre-2026 California spousal-impoverishment "
        "beneficiary is in the 2026 first-renewal transfer window where assets "
        "awaiting transfer to the community spouse may exceed the ordinary CSRA "
        "cap (DHCS ACWDL 26-02 p. 3)."
    )
    reference = ("https://www.dhcs.ca.gov/wp-content/uploads/2026/04/26-02.pdf#page=3",)

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
