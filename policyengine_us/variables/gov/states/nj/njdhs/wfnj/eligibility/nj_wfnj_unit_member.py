from policyengine_us.model_api import *


class nj_wfnj_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Counts in the New Jersey WFNJ assistance unit"
    definition_period = MONTH
    defined_for = StateCode.NJ
    documentation = """
    Everybody in the SPM unit counts, apart from people on SSI, people whose
    immigration status rules them out, and, where nj_wfnj_family_settled is
    true, a part-time student of 18 and a relative or unmarried partner whom
    the entries identify as outside the family (nj_wfnj_other_adult). For
    other adults outside the family, enter a separate SPM unit.
    """
    # N.J.A.C. 10:90-2.7(a)1 and 10:90-2.8(a)2-4
    reference = (
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48",
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=52",
    )

    def formula(person, period, parameters):
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        part_time_student = person("nj_wfnj_part_time_student", period)
        settled = person.spm_unit("nj_wfnj_family_settled", period)
        eligible_status = person("nj_wfnj_immigration_status_eligible", period)
        other = person("nj_wfnj_other_adult", period)
        return (
            eligible_status & ~receives_ssi & ~((part_time_student | other) & settled)
        )
