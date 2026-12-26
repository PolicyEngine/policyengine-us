from policyengine_us.model_api import *


class sheltered_workshop_pay(Variable):
    value_type = float
    entity = Person
    label = "Qualifying sheltered workshop pay"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Wages already included in employment income for services at a sheltered "
        "workshop. Include only pay earned solely from activities that are part "
        "of medical care when receiving that care is the main reason for being "
        "at the workshop."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/152#d_4"
