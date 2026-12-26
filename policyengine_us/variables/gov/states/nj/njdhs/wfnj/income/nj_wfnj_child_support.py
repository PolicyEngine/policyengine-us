from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    deeming_pairs,
    sum_by_unit,
)


class nj_wfnj_child_support(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support that counts for New Jersey WFNJ"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-3.8(h)
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=96"
    documentation = (
        "Support is for the child, so support entered on a parent counts for the "
        "child's unit even when the parent is not in it. Support entered on a "
        "child who is not in the unit does not."
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("age", period.this_year) >= 18
        ssi_adult = adult & person("nj_wfnj_immigration_status_eligible", period)
        counts = person("nj_wfnj_unit_member", period) | ssi_adult
        support = person("child_support_received", period)
        return spm_unit.sum(support * counts) + sum_by_unit(
            spm_unit, deeming_pairs(person, period), support
        )
