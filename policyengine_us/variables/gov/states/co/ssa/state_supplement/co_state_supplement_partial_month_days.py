from policyengine_us.model_api import *


class co_state_supplement_partial_month_days(Variable):
    value_type = int
    entity = Person
    label = "Days of Colorado AND-CS eligibility in a partial first month"
    definition_period = MONTH
    defined_for = StateCode.CO
    documentation = "Enter the days from initial eligibility through month-end. Zero denotes a full month."
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=64",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=8577#page=76",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=93",
    )

    def formula(person, period, parameters):
        # Apply only to months with an entry.
        return 0
