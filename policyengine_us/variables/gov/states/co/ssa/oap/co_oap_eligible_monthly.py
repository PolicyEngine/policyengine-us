from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ssa.oap.co_oap_eligible import (
    age_and_resource_test,
)


class co_oap_eligible_monthly(Variable):
    value_type = bool
    entity = Person
    label = "Colorado Old Age Pension eligibility in the payment month"
    definition_period = MONTH
    defined_for = StateCode.CO
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=49",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=75",
    )

    def formula(person, period, parameters):
        # 3.532(B)(3) switches an AND-CS client to OAP on the first day
        # of the sixtieth birthday month. Keep annual eligibility when
        # monthly age would not change the age test.
        year = period.this_year
        annual = person("co_oap_eligible", year)
        age = person("age_in_month", period)
        p = parameters(period).gov.states.co.ssa.oap
        changed = p.age_range.calc(age) != p.age_range.calc(person("age", year))
        if not changed.any():
            return annual
        return where(
            changed, age_and_resource_test(person, year, parameters, age), annual
        )
