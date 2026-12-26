from policyengine_us.model_api import *

# Middle school starts with grade 5 or 6, at 10 to 12. At 12, pupils
# are normally in grade 6 or 7. Not parameterized because this is an imputation
# of the grade rather than a policy rule.
MIDDLE_SCHOOL_AGE = 12


class nj_wfnj_exempt_student_earner(Variable):
    value_type = bool
    entity = Person
    label = "Student whose earnings are exempt for New Jersey WFNJ"
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-3.19(a)7
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=127"
    documentation = """
    A middle or secondary school student in the assistance unit. The rule asks
    for full-time school, which the model assumes. It takes people aged 12 to 17
    to be in middle or secondary school unless is_in_k12_school says otherwise.
    An entry for one person makes everybody without an entry count as not in
    school. At 18, is_in_secondary_school decides.
    """

    def formula(person, period, parameters):
        year = period.this_year
        middle_school = person("is_in_k12_school", year) & (
            person("age_in_month", period) >= MIDDLE_SCHOOL_AGE
        )
        in_school = middle_school | person("is_in_secondary_school", year)
        # A child needs a parent or a relative in the home (10:90-2.7(a)1), and a
        # parent under 18 has to live with an adult unless there is good cause
        # (10:90-2.17(a)1). The model doesn't test either. So where nobody is 18,
        # pay counts, and the exemption doesn't open a grant.
        with_adult = person.spm_unit.any(person("age_in_month", period) >= 18)
        return (
            in_school
            & with_adult
            & person("nj_wfnj_dependent_child", period)
            & person("nj_wfnj_unit_member", period)
        )
