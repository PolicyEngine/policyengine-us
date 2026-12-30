from policyengine_us.model_api import *


class sd_ssp_care_dependent_income(Variable):
    value_type = float
    entity = Person
    label = "South Dakota SSP care dependent family countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/Rules/Administrative/67:46:06:07"
    documentation = (
        "Monthly income of the qualifying family at home, counted under "
        "ARSD 67:46:04:01 through 67:46:04:09. Enter it on the care recipient."
    )
