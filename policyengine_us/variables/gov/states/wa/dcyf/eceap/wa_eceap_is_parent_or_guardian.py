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
        "when their household child count exceeds the sum of their linked "
        "children and the dependents they claim who could be their children: "
        "younger than them, without parent IDs and not their identified parents. "
        "Supply parent IDs or this input directly for ambiguous families."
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
        first_parent, second_parent = co_resident_parent_indices(person, period)
        for parent in (first_parent, second_parent):
            in_family = applicant_age & (parent >= 0) & (unit[parent] == unit)
            linked_parent[parent[in_family]] = True
            linked_children += np.bincount(parent[parent >= 0], minlength=person.count)

        without_ids = ~has_parent_ids(person, period)
        applicant_without_ids = applicant_age & without_ids
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        claimant = (
            ~applicant_age & head_or_spouse & person.tax_unit.any(applicant_without_ids)
        )

        # PAO-44/45 apply to the applicant's parents or guardians. A resident
        # child count can indicate a parent in another tax unit.
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        other_applicant = np.zeros(person.count, dtype=bool)
        other_child_dependents = np.zeros(person.count, dtype=int)
        age = person("age", period)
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
            # A resident child can be an adult dependent. A dependent older
            # than the filer, or the filer's identified parent, is not their child.
            is_own_parent = (member == first_parent) | (member == second_parent)
            other_child_dependents += (
                co_resident
                & same_tax_unit
                & unlinked_dependent[member]
                & (age[member] < age)
                & ~is_own_parent
            )

        resident_children = person("own_children_in_household", period)
        unassigned_children = resident_children - linked_children
        separate_filer = (
            ~applicant_age
            & person("is_parent", period)
            & other_applicant
            & (unassigned_children > where(head_or_spouse, other_child_dependents, 0))
        )
        return linked_parent | claimant | separate_filer
