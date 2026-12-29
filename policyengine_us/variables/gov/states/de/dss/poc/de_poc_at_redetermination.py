from policyengine_us.model_api import *


class de_poc_at_redetermination(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family's Delaware Purchase of Care eligibility is being redetermined this month"
    defined_for = StateCode.DE
    reference = (
        "https://dhss.delaware.gov/dss/division-of-social-services/child-care-assistance/",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(b)(1)",
    )
