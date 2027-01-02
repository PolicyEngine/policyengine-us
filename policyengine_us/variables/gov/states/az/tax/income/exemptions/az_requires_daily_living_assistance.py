from policyengine_us.model_api import *


class az_requires_daily_living_assistance(Variable):
    value_type = bool
    default_value = True
    documentation = (
        "Defaults to true. Set to false for a healthy parent who needs no "
        "help with daily activities. Residence is a separate test. Living "
        "with the filer until death qualifies, and a temporary hospital "
        "stay counts as time at home."
    )
    entity = Person
    label = "Whether the person requires assistance with activities of daily living"
    reference = "https://www.azleg.gov/ars/43/01023.htm"
    definition_period = YEAR
    defined_for = StateCode.AZ
