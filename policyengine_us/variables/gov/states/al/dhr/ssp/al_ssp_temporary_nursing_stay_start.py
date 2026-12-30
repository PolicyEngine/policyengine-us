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
        "Update it when a new stay begins, even if payments are continuous. "
        "Omit it or enter -1 to use the consecutive payment history."
    )
