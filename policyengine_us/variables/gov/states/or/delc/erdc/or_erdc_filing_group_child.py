from policyengine_us.model_api import *


class or_erdc_filing_group_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC child for filing group purposes"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(person, period, parameters):
        # OAR 414-175-0015(2)(d). Secondary enrollment proxies half-time attendance.
        age = person("age", period.this_year)
        limit = (
            parameters(period)
            .gov.states["or"]
            .delc.erdc.age_threshold.filing_group_child
        )
        student = person("is_in_secondary_school", period.this_year)
        return (age < limit) | ((age < limit + 1) & student)
