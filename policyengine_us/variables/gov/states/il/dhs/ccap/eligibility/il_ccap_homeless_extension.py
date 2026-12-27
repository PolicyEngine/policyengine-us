from policyengine_us.model_api import *


class il_ccap_homeless_extension(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP approved second homelessness period"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=135306#a_toc60"
