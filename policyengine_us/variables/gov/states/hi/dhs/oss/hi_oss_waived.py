from policyengine_us.model_api import *


class hi_oss_waived(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii optional state supplement waived"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058#e"
