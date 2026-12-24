from policyengine_us.model_api import *


class is_young_child_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Young children"
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396a/#l-1-B"

    formula = all_of_variables(
        ["is_young_child_for_medicaid_fc", "is_young_child_for_medicaid_nfc"]
    )
