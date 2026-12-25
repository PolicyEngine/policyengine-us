from policyengine_us.model_api import *


class ia_fip_birth_date(Variable):
    value_type = date
    default_value = date.min
    entity = Person
    label = "Date of birth for Iowa FIP"
    definition_period = YEAR
    documentation = "Supply an exact date in each modeled year to apply the birthday-month rules. Otherwise FIP uses annual age."
