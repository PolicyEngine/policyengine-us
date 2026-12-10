from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class IAFIPCaretakerRole(Enum):
    NONE = "Neither a parent nor a specified relative in the FIP family"
    PARENT = "Natural or adoptive parent in the home"
    INCLUDED_RELATIVE = (
        "Specified relative or stepparent who qualifies to join the grant"
    )
    EXCLUDED_RELATIVE = "Specified relative who cares for the child outside the grant"


class ia_fip_caretaker_role(Variable):
    value_type = Enum
    entity = Person
    possible_values = IAFIPCaretakerRole
    default_value = IAFIPCaretakerRole.NONE
    label = "Iowa FIP caretaker's relationship and participation"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31"
    )
    documentation = (
        "Specify the role for nonparental caretakers, stepparents, and unrelated "
        "adults when the relationship is known. Otherwise use co-resident parent "
        "links and presume adult filers or spouses in the child's tax and SPM "
        "units are parents when the child's links are unknown."
    )

    def formula(person, period, parameters):
        year = period.this_year
        child = person("ia_fip_is_child", period)
        first, second = co_resident_parent_indices(person, year)
        spm_unit = person.spm_unit
        unit_id = spm_unit.reference_entity.members_entity_id
        parents = np.concatenate(
            [
                parent[child & (parent >= 0) & (unit_id[parent] == unit_id)]
                for parent in (first, second)
            ]
        )
        linked_parent = np.bincount(parents, minlength=person.count) > 0

        unlinked_child = (
            child
            & ~has_parent_ids(person, year)
            & person("is_related_to_head_or_spouse", year)
        )
        presumed_parent = (
            ~child
            & person("is_tax_unit_head_or_spouse", year)
            & (~has_parent_ids(person, year) | person("is_parent", year))
            & person.tax_unit.any(unlinked_child)
            & spm_unit.any(unlinked_child)
        )
        return where(
            linked_parent | presumed_parent,
            IAFIPCaretakerRole.PARENT,
            IAFIPCaretakerRole.NONE,
        )
