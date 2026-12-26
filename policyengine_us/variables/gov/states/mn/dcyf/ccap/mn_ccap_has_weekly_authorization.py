from policyengine_us.model_api import *


class mn_ccap_has_weekly_authorization(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minnesota CCAP child has an existing high-quality weekly authorization"
    documentation = (
        "This entry carries forward until updated. "
        "Report an authorization carried into the month from the current "
        "certification period. Update it after a family request or a change "
        "in custody or parenting time that reduces authorized care."
    )
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=273"
