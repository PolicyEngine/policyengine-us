from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    after_support_paid,
    yearly,
)


class nj_wfnj_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-3",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-8",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-1",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        in_unit = person("nj_wfnj_unit_member", period)
        earned = yearly(person("nj_wfnj_countable_earned_income_person", period), 4)
        unearned = yearly(spm_unit("nj_wfnj_countable_unearned_income", period), 4)
        # N.J.A.C. 10:90-3.8(g)1 disregards support that a unit member pays.
        income = spm_unit.sum(earned * in_unit) + unearned
        return after_support_paid(spm_unit, period, income) / MONTHS_IN_YEAR
