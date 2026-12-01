from policyengine_us.model_api import *


class ut_ccap_special_needs_approved(Variable):
    value_type = bool
    entity = Person
    label = "Utah CCAP approved the child for special-needs care"
    definition_period = MONTH
    reference = "https://jobs.utah.gov/occ/provider/r986700.pdf#page=7"
