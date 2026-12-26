from policyengine_us.model_api import *


class or_erdc_caretaker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC filing group caretaker"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(person, period, parameters):
        member = person("or_erdc_filing_group_member", period)
        return member & ~person("or_erdc_filing_group_child", period)
