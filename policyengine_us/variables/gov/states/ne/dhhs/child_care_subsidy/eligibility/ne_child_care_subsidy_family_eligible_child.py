from policyengine_us.model_api import *


class ne_child_care_subsidy_family_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets the family test for a Nebraska Child Care Subsidy child, before any age limit"
    definition_period = MONTH
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=10"
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy.age_threshold
        age = person("age", period.this_year)
        # 392 NAC 2-006 requires one or more adults aged 19 or older, or a minor
        # parent, beside the child. An 18-year-old is a covered child only when
        # the unit has one other than themselves and their spouse.
        heads_family = (age >= p.special_needs + 1) | person(
            "is_parent", period.this_year
        )
        # A tax unit's dependent who shares a marital unit with one other person
        # may be that person's child. A spouse in another SPM unit isn't in this
        # family.
        marital_unit = person.marital_unit
        unit_index = person.spm_unit.reference_entity.members_entity_id
        has_spouse_in_unit = (
            (marital_unit.nb_persons() == 2)
            & (marital_unit.max(unit_index) == marital_unit.min(unit_index))
            & ~person("is_tax_unit_dependent", period.this_year)
        )
        self_and_spouse = where(
            has_spouse_in_unit, marital_unit.sum(heads_family), heads_family
        )
        lives_with_head = person.spm_unit.sum(heads_family) > self_and_spouse
        return person("is_child", period.this_year) | lives_with_head
