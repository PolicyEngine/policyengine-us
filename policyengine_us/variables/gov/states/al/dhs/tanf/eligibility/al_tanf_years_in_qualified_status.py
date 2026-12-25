from policyengine_us.model_api import *


class al_tanf_years_in_qualified_status(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Completed years in qualified status for Alabama TANF"
    documentation = (
        "Report completed years as of the benefit month. Unknown duration "
        "does not establish completion of the waiting period. Entry alone "
        "does not establish when qualified status began."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t8/s1613/",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=15",
    )
