from policyengine_us.model_api import *


class co_oap_grant_under_notice(Variable):
    value_type = float
    entity = Person
    label = "Colorado OAP monthly award protected by advance notice"
    documentation = (
        "Existing grant still payable while an adverse change is pending. "
        "Enter it only for months before the reduction takes effect. "
        "Income alone does not establish when the county gave notice."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CO
    # 9 CCR 2503-5 §§ 3.553(C)(2), 3.554(B)(1)
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=103"
