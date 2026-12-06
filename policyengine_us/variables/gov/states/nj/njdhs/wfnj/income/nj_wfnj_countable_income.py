from policyengine_us.model_api import *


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
        deeming_parent = person("nj_wfnj_deeming_parent", period)
        earned = person("nj_wfnj_countable_earned_income_person", period)
        unearned = spm_unit("nj_wfnj_countable_unearned_income", period)
        return spm_unit.sum(where(deeming_parent, 0, earned)) + unearned
