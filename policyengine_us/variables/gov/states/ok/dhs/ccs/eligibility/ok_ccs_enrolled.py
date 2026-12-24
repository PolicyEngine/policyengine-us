from policyengine_us.model_api import *


class ok_ccs_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family is already enrolled in the Oklahoma Child Care Subsidy"
    documentation = (
        "Enter true for a family that is renewing or has renewed, and false "
        "for a family that is applying. It defaults to false, so from February "
        "2027 a family gets the lower limit for new families. A family approved "
        "before February 2027 keeps the October 2026 limit until it renews: "
        "enter its approval month in ok_ccs_certified_assets. When it renews, "
        "enter the renewal month there too, or it keeps the October limit for "
        "12 months from approval."
    )
    defined_for = StateCode.OK
    reference = "https://oklahoma.gov/okdhs/newsroom/2026/september/comm252026.html"
