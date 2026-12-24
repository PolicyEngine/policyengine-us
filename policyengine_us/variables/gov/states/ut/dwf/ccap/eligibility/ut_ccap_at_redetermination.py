from policyengine_us.model_api import *


class ut_ccap_at_redetermination(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family is at its Utah CCAP annual redetermination"
    defined_for = StateCode.UT
    reference = "https://jobs.utah.gov/occ/provider/table1026.pdf#page=1"
