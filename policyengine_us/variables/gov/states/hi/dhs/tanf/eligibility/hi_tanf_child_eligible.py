from policyengine_us.model_api import *


class hi_tanf_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF child age and caretaker eligibility"
    definition_period = MONTH
    reference = (
        # PDF pages 8–9.
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=8",
    )
    defined_for = StateCode.HI
    documentation = "A co-resident adult family member or independent minor parent proxies a specified relative. Supply the eligibility flag directly for other verified relationships."

    def formula_2009_07_01(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        full_time_secondary = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        eligible_age = (age < 18) | ((age == 18) & full_time_secondary)
        adult_relative = (age >= 18) & ~eligible_age
        minor_parent = person("hi_tanf_independent_minor_parent", period)
        relative_count = person.family.sum(adult_relative | minor_parent)
        return eligible_age & (relative_count > minor_parent)
