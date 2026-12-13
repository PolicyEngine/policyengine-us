from policyengine_us.model_api import *


class part_d_lis_withdrawable_retirement_assets(Variable):
    value_type = float
    entity = Person
    label = "Withdrawable retirement account assets for Extra Help"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Value of countable retirement accounts convertible to cash within 20 "
        "workdays, net of withdrawal penalties."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3405"
