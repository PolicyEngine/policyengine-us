from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class mt_tanf_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible child for Montana TANF based on demographics"
    reference = "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103"
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dhs.tanf.age_threshold
        year = period.this_year
        age = person("age_in_month", period)
        # Prefer the student's own parent links, even across tax returns.
        unit = person.spm_unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, year)
        parent_in_unit = ((first >= 0) & (unit[first] == unit)) | (
            (second >= 0) & (unit[second] == unit)
        )
        # Without links, an older related filer can stand in for a caretaker.
        # A spouse alone does not establish a caretaker relationship.
        related = person("is_related_to_head_or_spouse", year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        caretaker_age = person.spm_unit.max(where(head_or_spouse & related, age, 0))
        is_parent = person("is_parent", year)
        tax_dependent = person("is_tax_unit_dependent", year)
        has_caretaker = where(
            has_parent_ids(person, year),
            parent_in_unit,
            (age < caretaker_age)
            & related
            & (person.marital_unit.nb_persons() != 2)
            & (~is_parent | tax_dependent),
        )
        separate_filer = has_caretaker & (person.tax_unit.nb_persons() == 1)
        # A minor parent can default to a tax dependent because only adults
        # are inferred as tax heads, even when the parent lives alone with a child.
        independent_parent = is_parent & ~has_caretaker
        dependent = separate_filer | (tax_dependent & ~independent_parent)

        attendance = person("mt_tanf_school_attendance", period)
        status = attendance.possible_values
        full_time_secondary = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        # Monthly school attendance does not describe equivalent training, but
        # someone who attends high school part time is not in that training.
        in_k12 = person("is_in_k12_school", year)
        full_time_training = (
            full_time_secondary & ~in_k12 & (attendance != status.ATTENDING)
        )
        full_time_school = where(
            attendance == status.USE_ANNUAL,
            full_time_secondary & in_k12,
            attendance == status.FULL_TIME_HIGH_SCHOOL,
        )
        age_limit = where(
            full_time_school | full_time_training, p.student_dependent, p.minor_child
        )

        return dependent & (age < age_limit)
