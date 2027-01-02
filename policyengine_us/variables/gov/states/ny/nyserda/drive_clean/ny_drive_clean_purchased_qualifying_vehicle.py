from policyengine_us.model_api import *


class ny_drive_clean_purchased_qualifying_vehicle(Variable):
    value_type = bool
    entity = Household
    label = "Purchased a qualifying new vehicle at an authorized dealership for the New York Drive Clean rebate program"
    definition_period = YEAR
    reference = "https://www.nyserda.ny.gov/-/media/Project/Nyserda/Files/Programs/Drive-Clean-NY/implementation-manual.pdf#pages=6,7"
    defined_for = StateCode.NY


class ny_drive_clean_purchased_before_march_21_2017(Variable):
    value_type = bool
    entity = Household
    label = "Purchased the vehicle before March 21, 2017"
    documentation = "Whether the qualifying vehicle was purchased before New York launched Drive Clean on March 21, 2017. This entry matters only in 2017. Leave it blank if the purchase date is unknown."
    definition_period = YEAR
    default_value = False
    reference = "https://www.nyserda.ny.gov/-/media/Project/Nyserda/Files/Programs/Drive-Clean-NY/implementation-manual.pdf#page=5"
    defined_for = StateCode.NY
