from policyengine_us.model_api import *


class or_erdc_filing_group_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC member of the application under assessment"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(person, period, parameters):
        group = person("or_erdc_filing_group_id", period)
        first = person.spm_unit.min(where(group > 0, group, np.inf))
        return group == first
