from policyengine_us.model_api import *


class mn_ccap_expedited_homeless_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for Minnesota CCAP expedited child care for homeless families"
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=272"
