import numpy as np

from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


class wa_eceap_is_parent_or_guardian(Variable):
    value_type = bool
    entity = Person
    label = "Parent or guardian of a Washington ECEAP applicant"
    definition_period = YEAR
    defined_for = StateCode.WA
    documentation = (
        "When supplying this input directly, identify all parents and guardians "
        "for the application. The default uses parent IDs where available and "
        "the tax unit head and spouse for children without parent IDs. A "
        "separately filing co-resident parent in the same SPM unit also counts "
        "if their parenthood evidence is not accounted for by linked children "
        "or other presumed dependents in their own tax unit. This fallback "
        "cannot identify all relationships; supply parent IDs or this input "
        "directly for ambiguous families."
    )
    reference = (
        # PDF pages 48-49
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        # PDF pages 5, 8
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=5",
    )

    def formula(person, period, parameters):
        # The shared income formula serves Birth to Three and preschool ages.
        applicant_age = person("age", period) < 6
        unit = person.spm_unit.reference_entity.members_entity_id
        linked_parent = np.zeros(person.count, dtype=bool)
        linked_children = np.zeros(person.count, dtype=int)
        for parent in co_resident_parent_indices(person, period):
            in_family = applicant_age & (parent >= 0) & (unit[parent] == unit)
            linked_parent[parent[in_family]] = True
            linked_children += np.bincount(
                parent[parent >= 0], minlength=person.count
            )

        without_ids = ~has_parent_ids(person, period)
        applicant_without_ids = applicant_age & without_ids
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        claimant = (
            ~applicant_age
            & head_or_spouse
            & person.tax_unit.any(applicant_without_ids)
        )

        # PAO-44/45 apply to the applicant's parents, not just tax filers
        # claiming the child. Own-child counts can indicate a co-resident
        # parent in another tax unit, but do not identify which child is theirs.
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        other_applicant = np.zeros(person.count, dtype=bool)
        other_dependents = np.zeros(person.count, dtype=int)
        unlinked_dependent = (
            ~applicant_age & without_ids & person("is_tax_unit_dependent", period)
        )
        for member in household_member_indices(person):
            co_resident = member >= 0
            same_tax_unit = tax_unit[member] == tax_unit
            other_applicant |= (
                co_resident
                & (unit[member] == unit)
                & ~same_tax_unit
                & applicant_without_ids[member]
            )
            other_dependents += (
                co_resident & same_tax_unit & unlinked_dependent[member]
            )

        # Do not infer the relationship if the parent has no unlinked children,
        # or if other unlinked dependents they claim explain their child count.
        # As in the shared unlinked_parent helper, a known is_parent input with
        # no linked children can stand in for a missing own-child count.
        unassigned_children = max_(
            person("own_children_in_household", period) - linked_children,
            linked_children == 0,
        )
        separate_filer = (
            ~applicant_age
            & person("is_parent", period)
            & other_applicant
            & (unassigned_children > where(head_or_spouse, other_dependents, 0))
        )
        return linked_parent | claimant | separate_filer
