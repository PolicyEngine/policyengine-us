from policyengine_us.model_api import *


class az_ccap_transitional_child_care(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Family receives Arizona Transitional Child Care"
    definition_period = MONTH
    defined_for = StateCode.AZ
    documentation = (
        "Former Cash Assistance participants who need child care to keep a job "
        "can receive Transitional Child Care under R6-5-4916(A). The six-child "
        "limit does not apply. From October 2025 the model charges at most three "
        "copays. A blank entry means the family does not receive this care."
    )
    # R6-5-4916(A) and R6-5-4918(D)(1)(b)(iv), PDF pages 34 and 37.
    reference = "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=34"
