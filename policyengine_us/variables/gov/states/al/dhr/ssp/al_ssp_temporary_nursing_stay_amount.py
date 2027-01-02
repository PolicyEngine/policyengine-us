from policyengine_us.model_api import *


class al_ssp_temporary_nursing_stay_amount(Variable):
    value_type = float
    entity = Person
    label = "Alabama SSP continued during a certified temporary nursing stay"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=74"
    documentation = (
        "Enter the existing monthly optional supplement during the first three "
        "months of a physician-certified stay expected to last at most 90 days. "
        "For consecutive stays, enter al_ssp_temporary_nursing_stay_start "
        "when each stay begins. The recipient must maintain the prior home and "
        "continue to pay for and receive home care. For SSI recipients, "
        "verify that SSI continues unreduced."
    )
