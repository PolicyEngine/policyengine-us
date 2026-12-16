from policyengine_us.model_api import *


class mn_ccap_at_redetermination(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "At Minnesota CCAP redetermination"
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/142E.03"
