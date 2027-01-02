from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class ut_ccap_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Utah CCAP gross countable income"
    definition_period = MONTH
    defined_for = StateCode.UT
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-700-710"
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.income
        person = spm_unit.members
        # Only the income of the CC client is counted, regardless of who
        # else lives in the household; if both parents live in the
        # household, both parents' income is counted (R986-700-710(4)(a)).
        # ut_ccap_is_client identifies the client per R986-700-702(2),
        # including foster parents whose income is counted
        # (R986-700-710(3)(g) and (4)(c)). The earned income of a child who
        # is not a parent is not counted (R986-700-710(4)(f)), while a
        # child's unearned income, such as child support paid on the
        # child's behalf, remains countable (R986-700-710(4)(d)(i));
        # Utah Code 15-2-1 ends minority at 18.
        is_client = person("ut_ccap_is_client", period.this_year)
        is_child = each_age_in_month(person, period) < 18
        earned_income = add(person, period, p.sources.earned)
        for source in p.sources.business:
            earned_income = earned_income + max_(person(source, period), 0)
        unearned_income = add(person, period, p.sources.unearned)
        counted_earned = spm_unit.sum(earned_income * is_client)
        counted_unearned = spm_unit.sum(unearned_income * (is_client | is_child))
        return counted_earned + counted_unearned
