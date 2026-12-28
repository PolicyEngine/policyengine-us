from policyengine_us.model_api import *


class az_lived_with_filer_all_year(Variable):
    value_type = bool
    default_value = True
    documentation = "Set to false if the person did not live in the filer's home for the whole year."
    entity = Person
    label = "Whether the person lived in the filer's principal residence for the entire tax year"
    reference = "https://www.azleg.gov/ars/43/01023.htm"
    definition_period = YEAR
    defined_for = StateCode.AZ
