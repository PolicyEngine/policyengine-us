from policyengine_us.model_api import *


class nj_wfnj_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # N.J.A.C. 10:90-3.8(h) and 3.9(e), PDF pages 96 and 99.
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=96",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.wfnj.income
        gross_unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        compensation = spm_unit("nj_wfnj_recurring_workers_compensation", period)
        child_support = add(spm_unit, period, ["child_support_received"])
        num_children = spm_unit("spm_unit_count_children", period.this_year)
        max_disregard = p.child_support_disregard.calc(num_children)
        child_support_disregard = min_(child_support, max_disregard)
        return max_(gross_unearned + compensation - child_support_disregard, 0)
