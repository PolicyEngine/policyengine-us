from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    entered_for,
)


class nj_wfnj_part_time_student(Variable):
    value_type = bool
    entity = Person
    label = "Part-time secondary school student of 18 for New Jersey WFNJ"
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-2.7(a)1
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48"
    documentation = """
    At 18, only a full-time student is a child for this program. This is true for a
    secondary school student of 18 for whom is_full_time_student is entered as false.
    Where nj_wfnj_family_settled is true, this student isn't in the assistance unit,
    and neither is their income. A student with a child of their own isn't covered,
    because the two can be a unit.
    """

    def formula(person, period, parameters):
        year = period.this_year
        limits = parameters.gov.hhs.tanf.cash.eligibility.age_limit
        if limits.non_student(period) is None:
            # No adult counts as a child before July 2010 in the model.
            return person.filled_array(False)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        return (
            person("nj_wfnj_dependent_child", period)
            & (person("age_in_month", period) >= p.non_student)
            & entered_for(person, "is_full_time_student", year)
            & ~person("is_full_time_student", year)
            & ~person("is_parent", year)
        )
