from policyengine_us.model_api import *


class co_ccap_qualifying_child_support_paid(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Verified current child support paid for Colorado CCAP"
    unit = USD
    documentation = (
        "Enter the verified amount paid this month under a current court "
        "order for children living outside the household. Exclude arrears."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=10425&fileName=8%20CCR%201403-1#page=28",
        # PDF pages 54-55
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=54",
    )

    def formula(person, period, parameters):
        # An unreported month has no verified payment. Do not carry one forward.
        return person.empty_array()
