from policyengine_us.model_api import *


class az_requires_daily_living_assistance(Variable):
    value_type = bool
    entity = Person
    label = "Whether the person requires assistance with activities of daily living"
    reference = "https://www.azleg.gov/ars/43/01023.htm"
    definition_period = YEAR
    defined_for = StateCode.AZ
