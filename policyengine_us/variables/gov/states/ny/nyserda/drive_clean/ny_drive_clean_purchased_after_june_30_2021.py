from policyengine_us.model_api import *


class ny_drive_clean_purchased_after_june_30_2021(Variable):
    value_type = bool
    entity = Household
    label = "Purchased the vehicle after June 30, 2021"
    documentation = "Whether the qualifying vehicle was purchased after June 30, 2021. This entry matters only for 2021, when the rebate amounts and base price limit changed mid-year."
    definition_period = YEAR
    default_value = False
    reference = "https://www.nyserda.ny.gov/-/media/Project/Nyserda/Files/Programs/Drive-Clean-NY/implementation-manual.pdf#page=8"
    defined_for = StateCode.NY
