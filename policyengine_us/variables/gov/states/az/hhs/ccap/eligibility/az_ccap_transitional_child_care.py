from policyengine_us.model_api import *


class az_ccap_transitional_child_care(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Family receives Arizona Transitional Child Care"
    definition_period = MONTH
    defined_for = StateCode.AZ
    # R6-5-4916(A) and R6-5-4918(D)(1)(b)(iv), PDF pages 34 and 37.
    reference = "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=34"
