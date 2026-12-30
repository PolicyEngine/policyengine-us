from policyengine_us.model_api import *


class nc_tanf_application_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    quantity_type = STOCK
    label = "North Carolina Work First application month"
    documentation = (
        "First month to consider for payment (January = 1). Leave blank to "
        "model the full year. Enrollment separately determines support routing."
    )
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf"
