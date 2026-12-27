from policyengine_us.model_api import *


class nj_wfnj_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Dependent child by age for New Jersey WFNJ"
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-2.7(a)1
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48"
    documentation = """
    Under 18, or under 19 in secondary school. At 18, the rule asks for full-time
    school. nj_wfnj_family_settled is false where an entry shows that a student of 18
    goes part-time. The rule also covers people under 21 in a special education
    program, which the model leaves out.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", period.this_year)
        limit = where(student, p.student, p.non_student)
        return person("age_in_month", period) < limit
