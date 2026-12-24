from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.eligibility.ia_fip_reported_caretaker_role import (
    IAFIPCaretakerRole,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


def shared_unit_id(person):
    """One id for each pair of a tax unit and an SPM unit."""
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity
    return tax_unit.astype(np.int64) * spm_unit.count + spm_unit.members_entity_id


class ia_fip_caretaker_role(Variable):
    value_type = Enum
    entity = Person
    possible_values = IAFIPCaretakerRole
    default_value = IAFIPCaretakerRole.NONE
    label = "Iowa FIP caretaker's relationship and participation"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31",
        "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1",
    )
    documentation = (
        "Uses ia_fip_reported_caretaker_role when supplied. Otherwise a "
        "co-resident whom an eligible child's parent ids name is a parent, "
        "that parent's spouse whom no eligible child's ids name is a "
        "stepparent, and the head and spouse of a tax unit are presumed to be "
        "the parents of an eligible child in it who has no parent ids."
    )

    def formula(person, period, parameters):
        year = period.this_year
        # A caretaker needs a child of their own who can qualify the family.
        child = person("ia_fip_is_child", period) & person(
            "ia_fip_immigration_status_eligible_person", period
        )
        unit_id = person.spm_unit.reference_entity.members_entity_id
        parents = np.concatenate(
            [
                parent[child & (parent >= 0) & (unit_id[parent] == unit_id)]
                for parent in co_resident_parent_indices(person, year)
            ]
        )
        linked_parent = np.bincount(parents, minlength=person.count) > 0

        # The child must share both the tax unit and the SPM unit.
        family = shared_unit_id(person)
        unlinked_child = child & ~has_parent_ids(person, year)
        filer = person("is_tax_unit_head_or_spouse", year)
        presumed_parent = (
            ~person("ia_fip_is_child", period)
            & filer
            & (~has_parent_ids(person, year) | person("is_parent", year))
            & np.isin(family, family[unlinked_child])
        )
        stepparent = person.marital_unit.any(linked_parent) | (
            filer & person.tax_unit.any(linked_parent & filer)
        )
        reported = person("ia_fip_reported_caretaker_role", period)
        r = IAFIPCaretakerRole
        derived = select(
            [linked_parent | presumed_parent, stepparent],
            [r.PARENT, r.STEPPARENT],
            default=r.NONE,
        )
        return where(reported == r.NOT_REPORTED, derived, reported.decode())
