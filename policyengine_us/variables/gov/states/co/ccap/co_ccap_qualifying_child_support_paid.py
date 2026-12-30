from policyengine_us.model_api import *


class co_ccap_qualifying_child_support_paid(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Verified current child support paid for Colorado CCAP"
    unit = USD
    documentation = (
        "Enter the verified amount paid this month under a current court "
        "order for children living outside the household. Exclude arrears. A "
        "month without an entry counts as no payment. The model doesn't read "
        "child_support_expense here, because that entry doesn't say whether "
        "the money is current support or arrears, and the rule deducts only "
        "current support."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=10425&fileName=8%20CCR%201403-1#page=28",
        # PDF pages 54-55
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=54",
    )

    def formula(person, period, parameters):
        # The model assumes no payment in an unreported month. Do not carry
        # one forward.
        return person.empty_array()
