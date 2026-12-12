from policyengine_us.model_api import *


class medicare_part_a_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled in Medicare Part A"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1395i-2#a",
        "https://www.law.cornell.edu/cfr/text/42/406.20",
    )
    documentation = (
        "Part A coverage in the month. Defaults to coverage for Medicare "
        "enrollees, except that a senior buying Part A must also have Part B. "
        "Set false for a Part B-only enrollee."
    )

    def formula(person, period, parameters):
        year = period.this_year
        min_age = parameters(period).gov.hhs.medicare.eligibility.min_age
        needs_part_b = (person("age", year) >= min_age) & ~person(
            "is_premium_free_part_a", year
        )
        return person("medicare_enrolled", year) & (
            ~needs_part_b | person("medicare_part_b_enrolled", year)
        )
