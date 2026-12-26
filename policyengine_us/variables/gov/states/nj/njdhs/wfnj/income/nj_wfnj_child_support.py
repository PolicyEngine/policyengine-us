from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    deeming_pairs,
    may_be_parent,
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
        "child who is not in the unit does not. Neither does support entered on a "
        "student of 18 who is not in it, where nj_wfnj_family_settled is true. But "
        "it counts if a child in the unit is the student's, or can be by the "
        "entries, because the support can be for that child. Parent ids for the "
        "younger child show whose it is."
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # Another adult on SSI may receive the child's support. A student of 18
        # is a child where the entries settle the family. The support of one who
        # can be a parent may be for the student or for the student's child.
        student = (
            person("nj_wfnj_dependent_child", period)
            & person.spm_unit("nj_wfnj_family_settled", period)
            & ~may_be_parent(person, period)
        )
        caretaker = (
            person("nj_wfnj_immigration_status_eligible", period)
            & (person("age", period.this_year) >= 18)
            & ~student
            & ~person("nj_wfnj_deeming_parent", period)
        )
        counts = person("nj_wfnj_unit_member", period) | caretaker
        support = person("child_support_received", period)
        return spm_unit.sum(support * counts) + sum_by_unit(
            spm_unit, deeming_pairs(person, period), support
        )
