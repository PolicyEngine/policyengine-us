from policyengine_us.model_api import *


class co_adult_financial_facility_months(Variable):
    value_type = int
    entity = Person
    label = "Full calendar months in an approved facility for Colorado Adult Financial programs"
    definition_period = MONTH
    defined_for = StateCode.CO
    documentation = "Enter consecutive full calendar months through this month in a qualifying approved facility once the stay reaches 30 consecutive days. For OAP, include a psychiatric facility only at age 65 or older. Zero denotes no qualifying full month. Federal SSI living arrangements alone do not establish approval or length of stay."
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=50",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=76",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=65",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=8577#page=76",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=93",
    )

    def formula(person, period, parameters):
        # Apply only to months with an entry.
        return 0
