from policyengine_us.model_api import *


class nj_wfnj_is_middle_school_student(Variable):
    value_type = bool
    entity = Person
    label = "Is a middle school student for New Jersey WFNJ"
    definition_period = YEAR
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-3.19(a)7
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=127"
    documentation = """
    Enter true for a full-time pupil of a middle school. Their earnings don't
    count. Those of a pupil of an elementary school do. For a secondary school,
    use is_in_secondary_school.
    """
