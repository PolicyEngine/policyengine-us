from policyengine_us.model_api import *


class co_ccap_incapacitated(Variable):
    value_type = bool
    entity = Person
    label = "Colorado CCCAP caretaker is unable to provide care"
    documentation = (
        "Supply the medically verified determination that this caretaker "
        "cannot care for the child in this month. The activity test also "
        "excuses a caretaker reported as incapable of self-care."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=17"
