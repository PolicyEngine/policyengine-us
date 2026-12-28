from policyengine_us.model_api import *


class mn_ccap_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Currently enrolled in Minnesota CCAP"
    documentation = (
        "If all work, study and other authorized activity have ended permanently, "
        "also enter mn_ccap_activity_end_date. Without that date, enrollment "
        "is assumed to cover the whole year."
    )
    defined_for = StateCode.MN
