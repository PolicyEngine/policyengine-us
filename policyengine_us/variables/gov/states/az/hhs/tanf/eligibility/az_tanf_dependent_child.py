from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    unlinked_parent,
)


class az_tanf_child_lives_with_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Child lives with an Arizona TANF qualifying caretaker or placement"
    documentation = (
        "Supply the child's qualifying residence or placement when it cannot "
        "be inferred from a co-resident parent or an adult in the same tax "
        "unit and SPM unit. Include applicable temporary-absence exceptions."
    )
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00101.htm"

    def formula(person, period, parameters):
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        adult = person("monthly_age", period) >= 18
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        caretaker_in_unit = adult & (
            person("is_parent", year) | person("is_tax_unit_head", year)
        )
        # An adult student cannot be their own caretaker (A.R.S. § 46-101(8)).
        other_caretakers = person.spm_unit.sum(caretaker_in_unit) - caretaker_in_unit
        presumed_caretaker = (other_caretakers > 0) & (
            person.spm_unit.min(tax_unit) == person.spm_unit.max(tax_unit)
        )
        return where(
            has_parent_ids(person, year),
            (first >= 0) | (second >= 0),
            presumed_caretaker,
        )


class az_tanf_child_has_parental_deprivation(Variable):
    value_type = bool
    entity = Person
    label = "Child meets Arizona TANF parental deprivation requirements"
    documentation = (
        "Supply the determination when known, including qualifying death, "
        "absence, incapacity, unemployment or underemployment. The default "
        "uses fewer than two resident parents as an absence proxy. Unknown "
        "parent slots can be filled by unlinked parents in the SPM unit."
    )
    definition_period = MONTH
    reference = (
        "https://dbmefaapolicy.azdes.gov/FAA3/Deprivation_for_CA_-_Overview.html"
    )

    def formula(person, period, parameters):
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        # A known nonresident parent is not an unknown parent.
        unknown = (person("parent_1_id", year) == 0).astype(int) + (
            person("parent_2_id", year) == 0
        )
        linked = (first >= 0).astype(int) + (second >= 0)
        candidates = unlinked_parent(person, year)
        available = person.spm_unit.sum(candidates) - candidates
        # A parent with additional unlinked children may already be counted.
        unit = person.spm_unit.reference_entity.members_entity_id
        for index in (first, second):
            available -= (index >= 0) & candidates[index] & (unit[index] == unit)
        return linked + min_(unknown, available) < 2


class az_tanf_student_meets_requirements(Variable):
    value_type = bool
    entity = Person
    label = "Meets Arizona TANF's student requirements at age 18"
    documentation = (
        "Supply true for full-time secondary or equivalent vocational or "
        "technical study with expected completion before the 19th birthday. "
        "Student status ends for this test in the month after it ends at school."
    )
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00101.htm"

    def formula(person, period, parameters):
        return person.filled_array(False)


class az_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Arizona TANF dependent child requirements"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00101.htm"
    defined_for = StateCode.AZ

    def formula_1997_08_01(person, period, parameters):
        p = parameters(period).gov.states.az.hhs.tanf.eligibility.age_limit
        age = person("monthly_age", period)
        student = person("az_tanf_student_meets_requirements", period)
        age_eligible = (age >= 0) & (age < where(student, p.student, p.non_student))
        return (
            age_eligible
            & person("az_tanf_child_lives_with_caretaker", period)
            & person("az_tanf_child_has_parental_deprivation", period)
        )
