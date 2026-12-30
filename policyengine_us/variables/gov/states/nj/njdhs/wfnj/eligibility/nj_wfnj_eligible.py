from policyengine_us.model_api import *


class nj_wfnj_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Jersey WFNJ eligible"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-1",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-20",
    )

    def formula(spm_unit, period, parameters):
        income_eligible = spm_unit("nj_wfnj_income_eligible", period)
        resources_eligible = spm_unit("nj_wfnj_resources_eligible", period)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        has_eligible_member = spm_unit("nj_wfnj_eligible_unit_size", period) > 0
        # N.J.A.C. 10:90-2.7(a)1: a part-time student of 18 who is left out isn't a child
        # for whom the others can get the grant.
        person = spm_unit.members
        settled = person.spm_unit("nj_wfnj_family_settled", period)
        # A pregnancy outside the unit cannot qualify the family either.
        student = person("nj_wfnj_part_time_student", period)
        other = person("nj_wfnj_other_adult", period)
        left_out = (student | other) & settled
        meets = person("is_person_demographic_tanf_eligible", period)
        only_left_out = spm_unit.any(left_out) & ~spm_unit.any(meets & ~left_out)
        return (
            income_eligible
            & resources_eligible
            & demographic_eligible
            & has_eligible_member
            & ~only_left_out
        )
