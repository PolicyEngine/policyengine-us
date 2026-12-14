from policyengine_us.model_api import *


class business_is_qualified(Variable):
    value_type = bool
    entity = Person
    label = "Business is qualified"
    unit = USD
    documentation = "Whether all income from self-employment, partnerships and S-corporations is from qualified businesses. A qualified trade or business is any trade or business other than a specified service trade or business, or employment. The list of specified service trades can be found at https://uscode.house.gov/us/usc/t26/s1202/#e-3-A."
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s199A/#d-1",
        "https://uscode.house.gov/us/usc/t26/s1202/#e-3-A",
    )
    default_value = True
