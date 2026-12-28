from policyengine_us.model_api import *


class mn_ccap_weekly_schedule(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minnesota CCAP family and provider agreed to a weekly schedule"
    documentation = "This entry carries forward until updated."
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=273"
