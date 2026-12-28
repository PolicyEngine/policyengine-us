from policyengine_us.model_api import *


class nj_wfnj_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Counts in the New Jersey WFNJ assistance unit"
    definition_period = MONTH
    defined_for = StateCode.NJ
    documentation = """
    Everybody in the SPM unit counts, apart from people on SSI, people whose
    immigration status rules them out, and a student of 18 who goes to school
    part-time (nj_wfnj_part_time_student) in a family whose entries settle who
    belongs to it (nj_wfnj_family_settled). That includes a partner who isn't the
    child's parent, or a relative beside a parent. The rule leaves these out
    (10:90-2.7(a)1). Enter them in an SPM unit of their own to do the same.
    """
    # N.J.A.C. 10:90-2.8(a)2-4
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=52"

    def formula(person, period, parameters):
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        part_time_student = person("nj_wfnj_part_time_student", period)
        settled = person.spm_unit("nj_wfnj_family_settled", period)
        eligible_status = person("nj_wfnj_immigration_status_eligible", period)
        return eligible_status & ~receives_ssi & ~(part_time_student & settled)
