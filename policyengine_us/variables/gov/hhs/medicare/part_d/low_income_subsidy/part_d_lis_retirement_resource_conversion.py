from policyengine_us.model_api import *


class part_d_lis_retirement_resource_conversion(Variable):
    value_type = float
    entity = Person
    label = "Retirement withdrawals that convert a resource to cash"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Part of annual retirement distributions received from converting a fund already "
        "countable as a resource. Periodic retirement income is excluded from this input."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3305"
