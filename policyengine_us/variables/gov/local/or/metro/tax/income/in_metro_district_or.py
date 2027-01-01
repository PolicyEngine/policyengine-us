from policyengine_us.model_api import *


class in_metro_district_or(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    default_value = False
    label = "Lives in the Metro district in Oregon"
    documentation = (
        "Metro covers only parts of Multnomah, Washington and Clackamas "
        "counties. The model knows the county but cannot infer district "
        "residency. Set this to true if the household lives in the district."
    )
    reference = "https://www.portland.gov/revenue/personal-tax"
