from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
)


class az_tanf_child_lives_with_caretaker(Variable):
    value_type = int
    entity = Person
    label = "Child lives with an Arizona TANF qualifying caretaker or placement"
    documentation = (
        "Enter 1 for a qualifying caretaker or placement and 2 for no. "
        "Leave at 0 to infer residence from family members."
    )
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00101.htm"

    def formula(person, period, parameters):
        return 0


class az_tanf_caretaker_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Arizona TANF caretaker residence requirements"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00101.htm"

    def formula_1997_08_01(person, period, parameters):
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        eligible = (first >= 0) | (second >= 0)
        limits = parameters(period).gov.states.az.hhs.tanf.eligibility.age_limit
        adult = person("age_in_month", period) >= limits.non_student
        caretaker = person("is_parent", year) | (
            adult
            & (person("is_tax_unit_head", year) | person("is_tax_unit_spouse", year))
        )
        tax = person.tax_unit.reference_entity.members_entity_id
        spm = person.spm_unit.reference_entity.members_entity_id
        rows = np.arange(len(caretaker))
        # Tax units can span homes. Only consider other household members.
        for other in household_member_indices(person):
            same_unit = (tax[other] == tax) | (spm[other] == spm)
            eligible |= (other >= 0) & (other != rows) & same_unit & caretaker[other]
        # Without an adult or a known parent, a minor parent and baby
        # may lack links. A child living alone still needs a placement.
        unlinked = ~person.spm_unit.any(adult | person("is_parent", year))
        eligible |= unlinked & (person.spm_unit.nb_persons() > 1)
        finding = person("az_tanf_child_lives_with_caretaker", period)
        return where(finding == 0, eligible, finding == 1)


class az_tanf_child_has_parental_deprivation(Variable):
    value_type = bool
    entity = Person
    label = "Child meets Arizona TANF parental deprivation requirements"
    documentation = (
        "Supply the determination when known, including qualifying death, "
        "absence, incapacity, unemployment or underemployment. Assume the "
        "condition is met unless a negative determination is supplied."
    )
    definition_period = MONTH
    reference = (
        # § 46-101(8): "unemployment of the supporting parent" or
        # "physical or mental incapacity of a parent".
        "https://www.azleg.gov/ars/46/00101.htm",
        # § 46-292(O): "Assistance shall not be denied or terminated under this
        # article because the principal wage earner works one hundred or more
        # hours per month."
        "https://www.azleg.gov/ars/46/00292.htm",
    )
    default_value = True


class az_tanf_student_meets_requirements(Variable):
    value_type = int
    entity = Person
    label = "Meets Arizona TANF's student requirements at age 18"
    documentation = (
        "Enter 1 for qualifying study and completion before 19, or 2 for no. "
        "Enter 2 if the pupil will finish school after turning 19. "
        "At 0 assume secondary enrollment meets the requirements unless "
        "the student is reported as part-time. "
        "Student status ends for this test in the month after it ends at school."
    )
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00101.htm"

    def formula(person, period, parameters):
        return 0


class az_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Arizona TANF dependent child requirements"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00101.htm"
    defined_for = StateCode.AZ

    def formula_1997_08_01(person, period, parameters):
        p = parameters(period).gov.states.az.hhs.tanf.eligibility.age_limit
        age = person("age_in_month", period)
        finding = person("az_tanf_student_meets_requirements", period)
        year = period.this_year
        part_time = reported(person, "is_full_time_student", year) & ~person(
            "is_full_time_student", year
        )
        student = where(
            finding == 0,
            person("is_in_secondary_school", year) & ~part_time,
            finding == 1,
        )
        age_eligible = (age >= 0) & (age < where(student, p.student, p.non_student))
        return (
            age_eligible
            & person("az_tanf_caretaker_eligible", period)
            & person("az_tanf_child_has_parental_deprivation", period)
        )
