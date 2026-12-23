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
        # the unit has one other than themselves and their spouse or partner.
        heads_family = (age >= p.special_needs + 1) | person(
            "is_parent", period.this_year
        )
        # A spouse or partner isn't the child's relative under 2-006, so leave
        # out one partner. A tax unit's dependent who shares a marital unit with
        # one other person may be that person's child. A spouse in another SPM
        # unit isn't in this family.
        spm_unit = person.spm_unit
        marital_unit = person.marital_unit
        spm_unit_id = spm_unit.reference_entity.members_entity_id
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        is_couple_in_unit = (
            (marital_unit.nb_persons() == 2)
            & (marital_unit.max(spm_unit_id) == marital_unit.min(spm_unit_id))
            & ~is_dependent
        )
        # Spouses in separate tax units can each have a marital unit of their
        # own. Two such adults are a couple if both report a cohabiting spouse.
        tax_unit_id = person.tax_unit.reference_entity.members_entity_id
        reports_spouse = (
            (age >= p.special_needs)
            & (marital_unit.nb_persons() == 1)
            & person.tax_unit("cohabitating_spouses", period.this_year)
            & ~is_dependent
        )
        highest_tax_unit_id = spm_unit.max(where(reports_spouse, tax_unit_id, -1))
        is_couple_filing_apart = (
            reports_spouse
            & (spm_unit.sum(reports_spouse) == 2)
            & (spm_unit.sum(reports_spouse & (tax_unit_id == highest_tax_unit_id)) == 1)
        )
        # The inputs also link a spouse or unmarried partner to the household
        # head. When no one is entered as the head, any one adult counts as it.
        is_head = person("is_household_head", period.this_year)
        may_be_head = is_head | ~person.household.any(is_head)
        is_partner = person("is_household_spouse", period.this_year) | person(
            "is_unmarried_partner_of_household_head", period.this_year
        )
        partner_heads_family = select(
            [is_couple_in_unit, is_couple_filing_apart, is_partner, is_head],
            [
                marital_unit.sum(heads_family) > heads_family,
                spm_unit.sum(heads_family & reports_spouse) > heads_family,
                spm_unit.any(heads_family & may_be_head),
                spm_unit.any(heads_family & is_partner),
            ],
            default=False,
        )
        others_heading_family = spm_unit.sum(heads_family) - heads_family
        lives_with_head = others_heading_family > partner_heads_family
        return person("is_child", period.this_year) | lives_with_head
