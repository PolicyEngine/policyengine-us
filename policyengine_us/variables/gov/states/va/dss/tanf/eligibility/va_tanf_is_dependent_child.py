from policyengine_us.model_api import *


class va_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets Virginia TANF dependent-child age and living arrangement rules"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "A co-resident adult or parent in the SPM unit stands in for a "
        "qualifying caretaker. Supply this value for the month when a known "
        "caretaker relationship, authorized placement or school status "
        "differs from the available inputs. When supplying monthly_age, give it "
        "for all unit members in that month."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title63.2/chapter6/section63.2-602/"
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("monthly_age", period)
        p = parameters(period).gov.states.va.dss.tanf.eligibility.age_limit
        full_time_secondary = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        age_eligible = age < where(full_time_secondary, p.student, p.non_student)

        potential_caretaker = (
            (age >= p.non_student)
            | person("is_mother", year)
            | person("is_father", year)
        )
        has_caretaker = person.spm_unit.sum(potential_caretaker) > potential_caretaker
        return age_eligible & has_caretaker
