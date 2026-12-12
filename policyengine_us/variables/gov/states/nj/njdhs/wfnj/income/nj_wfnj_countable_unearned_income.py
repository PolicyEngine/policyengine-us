from policyengine_us.model_api import *


class nj_wfnj_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=119"  # N.J.A.C. 10:90-3.16(b) and 3.8(h)

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.wfnj.income
        person = spm_unit.members
        deeming_parent = person("nj_wfnj_deeming_parent", period)
        unearned = person("tanf_gross_unearned_income", period)
        gross_unearned = spm_unit.sum(where(deeming_parent, 0, unearned))
        support = add(person, period, ["child_support_received"])
        child_support = spm_unit.sum(where(deeming_parent, 0, support))
        num_children = spm_unit("spm_unit_count_children", period.this_year)
        max_disregard = p.child_support_disregard.calc(num_children)
        child_support_disregard = min_(child_support, max_disregard)
        deemed = spm_unit("nj_wfnj_deemed_income", period)
        return max_(gross_unearned - child_support_disregard, 0) + deemed
