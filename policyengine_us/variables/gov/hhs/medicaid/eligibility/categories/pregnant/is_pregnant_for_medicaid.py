from policyengine_us.model_api import *


class is_pregnant_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Pregnant people"
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396a/#l-1-A"

    formula = all_of_variables(
        ["is_pregnant_for_medicaid_fc", "is_pregnant_for_medicaid_nfc"]
    )
