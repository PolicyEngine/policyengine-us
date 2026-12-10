from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def _nonparent_caregiver_indices(person, year, adult):
    caregiver_id = person("mn_mfip_nonparent_caregiver_id", year)
    caregiver = np.full(person.count, -1, dtype=int)
    if not np.any(caregiver_id):
        return caregiver

    person_id = person("person_id", year)
    own_index = np.arange(person.count)
    matches = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        match = (
            (member >= 0)
            & (member != own_index)
            & (caregiver_id != 0)
            & (person_id[member] == caregiver_id)
        )
        caregiver = where(match, member, caregiver)
        matches += match
    return where((matches == 1) & adult[caregiver], caregiver, -1)


class mn_mfip_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the modeled Minnesota MFIP family"
    documentation = (
        "Models one MFIP assistance unit per SPM unit. Use separate SPM units "
        "to represent multiple grants in the same household, including a "
        "nonparent caregiver who elects to stay outside a child's grant."
    )
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.02#stat.142G.02.12",
        "https://www.revisor.mn.gov/statutes/cite/142G.14",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.2",
    )

    def formula(person, period, parameters):
        year = period.this_year
        adult = person("age", year) >= 18
        pregnant = person("is_pregnant", year)
        child = person("is_person_demographic_tanf_eligible", period) & (
            ~pregnant | ~adult
        )
        first, second = co_resident_parent_indices(person, year)
        has_parent = (first >= 0) | (second >= 0)
        kin = where(has_parent, -1, _nonparent_caregiver_indices(person, year, adult))

        # A minor parent needs a qualifying home or a residence exception.
        parenting = np.zeros(person.count, dtype=bool)
        for parent in (first, second):
            parenting[parent[child & (parent >= 0)]] = True
        minor_parent = (
            parenting & ~adult & ~person("mn_mfip_minor_parent_emancipated", year)
        )
        eligible_home = (
            ((first >= 0) & adult[first])
            | ((second >= 0) & adult[second])
            | (kin >= 0)
            | person("mn_mfip_minor_parent_residence_met", period)
        )
        eligible_parent = ~minor_parent | eligible_home
        first = where(eligible_parent[first], first, -1)
        second = where(eligible_parent[second], second, -1)

        # A reported count identifies the children only when the household
        # consists of one adult and exactly that many children.
        own_children = person("own_children_in_household", year)
        known_parent = (
            adult
            & (own_children > 0)
            & (own_children == person.household.nb_persons() - 1)
            & (person.household.sum(adult) == 1)
        )
        fallback_child = (
            child
            & ~has_parent_ids(person, year)
            & (kin < 0)
            & person.household.any(known_parent)
        )
        fallback_parent = known_parent & person.spm_unit.any(fallback_child)
        spm_ids = person.spm_unit.reference_entity.members_entity_id

        with_caregiver = child & (
            (first >= 0) | (second >= 0) | (kin >= 0) | fallback_child
        )
        caregivers = fallback_parent.copy()
        minor_grant = minor_parent & eligible_home
        for parent in (first, second, kin):
            same_grant = with_caregiver & (parent >= 0) & (spm_ids == spm_ids[parent])
            caregivers[parent[same_grant]] = True
        for parent in (first, second):
            minor_grant |= with_caregiver & (parent >= 0) & minor_parent[parent]

        tax_spouse = person("is_tax_unit_spouse", year)
        tax_head = person("is_tax_unit_head", year)
        pregnant_spouse = (tax_spouse & person.tax_unit.any(tax_head & pregnant)) | (
            tax_head & person.tax_unit.any(tax_spouse & pregnant)
        )
        ordinary_grant = (
            with_caregiver | caregivers | (pregnant & eligible_parent) | pregnant_spouse
        )
        return where(person.spm_unit.any(minor_grant), minor_grant, ordinary_grant)
