from policyengine_us.model_api import *


class co_ccap_incapacitated(Variable):
    value_type = bool
    entity = Person
    label = "Colorado CCCAP caretaker is unable to provide care"
    documentation = (
        "Supply the medically verified determination that this caretaker "
        "cannot care for the child in this month. Inability to provide "
        "self-care is used as a proxy when the determination is unavailable."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=17"

    def formula(person, period, parameters):
        return person("is_incapable_of_self_care", period.this_year)
