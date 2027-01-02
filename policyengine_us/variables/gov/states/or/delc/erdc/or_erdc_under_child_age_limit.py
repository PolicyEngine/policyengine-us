from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class or_erdc_under_child_age_limit(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC age test for a child"
    documentation = (
        "True under 18, or at 18 in secondary school, for married people too. "
        "or_erdc_filing_group_child leaves out married people."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0002"
    )

    def formula(person, period, parameters):
        # OAR 414-175-0002(11). Secondary enrollment proxies half-time attendance.
        age = each_age_in_month(person, period)
        limit = (
            parameters(period)
            .gov.states["or"]
            .delc.erdc.age_threshold.filing_group_child
        )
        student = person("is_in_secondary_school", period.this_year)
        return (age < limit) | ((age < limit + 1) & student)
