from policyengine_us.model_api import *


class co_oap_first_month_fraction(Variable):
    value_type = float
    entity = Person
    label = "Colorado OAP first-month payment fraction"
    documentation = (
        "Decimal from the partial-month table in section 3.581(D)(4) for "
        "the number of eligible days in the first month. Use one for full months."
    )
    unit = "/1"
    default_value = 1.0
    definition_period = MONTH
    defined_for = StateCode.CO
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=75",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=134",
    )
