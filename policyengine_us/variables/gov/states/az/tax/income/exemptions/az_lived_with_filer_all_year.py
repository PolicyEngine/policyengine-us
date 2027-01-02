from policyengine_us.model_api import *


class az_lived_with_filer_all_year(Variable):
    value_type = bool
    default_value = True
    documentation = (
        "Defaults to true. Set to false if the person did not live with the "
        "filer all year. Living with the filer until death qualifies, and "
        "a temporary hospital stay counts as time at home. For a healthy "
        "parent who needs no help, set az_requires_daily_living_assistance "
        "to false even if the parent lived with the filer all year."
    )
    entity = Person
    label = "Whether the person lived in the filer's principal residence for the entire tax year"
    reference = "https://www.azleg.gov/ars/43/01023.htm"
    definition_period = YEAR
    defined_for = StateCode.AZ
