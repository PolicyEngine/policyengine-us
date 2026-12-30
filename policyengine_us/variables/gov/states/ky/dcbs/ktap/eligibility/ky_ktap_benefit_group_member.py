from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    linked_child_count,
)


class ky_ktap_benefit_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Included in the Kentucky K-TAP benefit group"
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=3",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=3",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13743/document.engrossed.pdf#page=5",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=11",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        role = ky_ktap_group_role(person, period)
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        return role & ~receives_ssi


def ky_ktap_group_role(person, period):
    """Apply relationship and program exclusions before the dated SSI test for care."""
    # Parent links take precedence. In their absence, use adult SPM
    # members as prospective caregivers, keeping school children in
    # their child role when their monthly age changes.
    year = period.this_year
    adult = person("is_adult", year)
    secondary = person("is_in_secondary_school", year)
    linked_child = (person("co_resident_parent_1_index", year) >= 0) | (
        person("co_resident_parent_2_index", year) >= 0
    )
    parent = person("is_parent", year)
    caregiver = parent | (adult & ~secondary & ~linked_child)
    child = person("ky_ktap_is_child", period)
    # A pair inferred from age alone can be a grandparent and a student.
    # Use the model parent-age-gap proxy only where relationships are missing.
    couple = (person.marital_unit.nb_persons() == 2) & ~person.marital_unit(
        "is_couple_inferred_from_ages", year
    )
    age = person("age_in_month", period)
    oldest = person.spm_unit.max(where(caregiver, age, 0))
    same_generation = oldest - age < PARENT_AGE_GAP
    spouse = couple & person.marital_unit.any(caregiver)
    caregiver |= ~child & ~linked_child & (spouse | same_generation)
    # When a couple cares for the child, an additional adult does not
    # qualify just by sharing the home. Keep identified parents.
    has_couple = person.spm_unit.any(couple & caregiver)
    caregiver = parent | (caregiver & (~has_couple | couple))
    # Section 2 concerns parents of qualifying children. A couple named
    # only by their adult daughter cannot displace her and her baby.
    direct = linked_child_count(person, year, children=child) > 0
    outside_couple = person.spm_unit.any(direct & ~couple)
    own = person("own_children_in_household", year)
    additional = own > linked_child_count(person, year)
    caregiver = where(outside_couple & has_couple, direct | additional, caregiver)
    excluded = person("ky_ktap_receives_state_supplementation", period) | person(
        "ky_ktap_stepparent_without_common_child", period
    )
    return (child | caregiver) & ~excluded
