from policyengine_us.model_api import *


class al_ssp_temporary_nursing_stay_start(Variable):
    value_type = int
    default_value = -1
    entity = Person
    label = "Start month of the current certified Alabama SSP temporary nursing stay"
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=74"
    documentation = (
        "Enter the first month of the current certified stay as YYYYMM. "
        "Enter it when a new stay begins, even if payments are continuous. "
        "It holds for that month and the next two. "
        "Without a start in this month or the two before it, the "
        "consecutive payment history decides."
    )
