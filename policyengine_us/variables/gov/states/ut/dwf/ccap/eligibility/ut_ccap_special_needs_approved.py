from policyengine_us.model_api import *


class ut_ccap_special_needs_approved(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Whether Utah DWS approved special-needs child care for this child"
    defined_for = StateCode.UT
    reference = "https://jobs.utah.gov/occ/provider/r986700.pdf#page=7"
