from policyengine_us.model_api import *


class is_adult_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Working-age and childless adults"
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396a/#a-10-A-i-VIII"

    formula = all_of_variables(
        ["is_adult_for_medicaid_fc", "is_adult_for_medicaid_nfc"]
    )
