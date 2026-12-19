from policyengine_us.model_api import *


class vt_reach_up_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Reach Up dependent child"
    definition_period = MONTH
    reference = "https://legislature.vermont.gov/statutes/section/33/011/01101"
    defined_for = StateCode.VT

    def formula_2024_01_01(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        secondary_student = person("is_in_secondary_school", year)
        full_time_student = person("is_full_time_student", year)
        dependent = person("is_tax_unit_dependent", year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)

        p = parameters(period).gov
        federal = p.hhs.tanf.cash.eligibility.age_limit
        federal_age_eligible = age < where(
            secondary_student, federal.student, federal.non_student
        )
        vermont_age_limit = (
            p.states.vt.dcf.reach_up.eligibility.full_time_secondary_student_age_limit
        )
        # Age below the limit stands in for expected completion before that age.
        older_student_eligible = (
            secondary_student & full_time_student & (age < vermont_age_limit)
        )
        return (
            dependent
            & ~head_or_spouse
            & (federal_age_eligible | older_student_eligible)
        )
