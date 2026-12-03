from policyengine_us.model_api import *


class mn_ccap_approved_biweekly_copay(Variable):
    value_type = float
    entity = SPMUnit
    label = "Approved Minnesota CCAP biweekly copayment"
    documentation = (
        "Enter the household's approved biweekly fee during certification. "
        "The fee carries forward to later months. Set it to -1 at "
        "redetermination or when there is no approved fee to apply."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    default_value = -1
    reference = "https://www.revisor.mn.gov/statutes/cite/142E.15"
