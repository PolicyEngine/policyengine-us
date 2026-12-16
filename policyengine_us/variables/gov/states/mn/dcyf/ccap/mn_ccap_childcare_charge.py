from policyengine_us.model_api import *


class mn_ccap_childcare_charge(Variable):
    value_type = float
    default_value = -1
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Actual monthly child care charge for a Minnesota CCAP child"
    documentation = (
        "Leave unset if only the family's total child care expense is known."
    )
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/142E.17#stat.142E.17.1"
