from policyengine_us.model_api import *


class co_adult_financial_in_unapproved_facility(Variable):
    value_type = bool
    entity = Person
    label = "Colorado Adult Financial programs resident of an unlicensed private or uncertified public facility"
    definition_period = MONTH
    defined_for = StateCode.CO
    documentation = "Enter true for a month in an unlicensed private or uncertified public facility."
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=50",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=76",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=65",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=8577#page=76",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=93",
    )

    def formula(person, period, parameters):
        # Apply only to months with an entry.
        return False
