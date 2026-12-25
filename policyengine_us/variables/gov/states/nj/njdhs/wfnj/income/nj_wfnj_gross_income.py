from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    deemed_income,
)


class nj_wfnj_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ gross income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=109"  # N.J.A.C. 10:90-3.12(d)

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        in_unit = person("nj_wfnj_unit_member", period)
        earned = person("tanf_gross_earned_income", period)
        own = spm_unit.sum(
            (earned + person("nj_wfnj_unearned_income", period)) * in_unit
        )
        # The initial test takes no earned income disregard (10:90-3.8(a)).
        return (
            own
            + spm_unit("nj_wfnj_child_support", period)
            + deemed_income(spm_unit, period, earned)
        )
