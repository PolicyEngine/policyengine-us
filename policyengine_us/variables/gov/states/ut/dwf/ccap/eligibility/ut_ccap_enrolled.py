from policyengine_us.model_api import *


class ut_ccap_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family is enrolled in Utah CCAP"
    defined_for = StateCode.UT
    reference = "https://jobs.utah.gov/occ/provider/table1026.pdf#page=1"
