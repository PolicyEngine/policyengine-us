from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
    unlinked_parent,
)


class ma_ccfa_is_parent(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts CCFA parent of an applying child"
    definition_period = YEAR
    defined_for = StateCode.MA
    documentation = (
        "606 CMR 10.02 and 10.04. Count parents of dependent children, "
        "their spouses and tax filers claiming a child. Without parent IDs, "
        "child counts or reported parent status, every nondependent head "
        "or spouse counts, including another adult filing alone. Enter the "
        "parent's child count to exclude a roommate in a separate tax unit. "
        "A grandparent known only by a child count still counts as a parent."
    )
    reference = (
        # PDF pages 4-5, 13
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4",
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=22",
        # PDF pages 19, 22
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=19",
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        child = dependent & person("is_child", period)
        parent = (linked_child_count(person, period, child) > 0) | unlinked_parent(
            person, period
        )
        # An is_parent input in another household can mask this child count.
        parent |= person("own_children_in_household", period) > linked_child_count(
            person, period
        )
        filer = person("is_tax_unit_head_or_spouse", period) & ~dependent
        caregiver = parent | (filer & person.tax_unit.any(child))

        # A spouse can file separately but must live in the same SPM unit.
        marital_unit = person.marital_unit
        unit_id = person.spm_unit.reference_entity.members_entity_id
        couple = (marital_unit.nb_persons() == 2) & (
            marital_unit.min(unit_id) == marital_unit.max(unit_id)
        )
        spouse = couple & ~dependent & marital_unit.any(caregiver & ~dependent)
        identified = caregiver | spouse
        return where(person.spm_unit.any(parent), identified, filer)
