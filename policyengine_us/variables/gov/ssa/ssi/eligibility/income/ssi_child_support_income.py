from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_child import (
    _ssi_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)


class ssi_child_support_income(Variable):
    value_type = float
    entity = Person
    label = "Child support that SSI counts as this person's income"
    documentation = (
        "Child support before the one-third exclusion, as income of the child "
        "it is paid for. child_support_received may be entered for the child "
        "or for the parent. An amount entered for a parent is divided equally "
        "among that parent's children at home: the ones whose parent ids name "
        "the parent, and the tax unit's children who have no parent ids. For "
        "those, the tax unit's head counts as a parent, and so does the "
        "head's husband or wife or anybody entered as a parent. An adult with "
        "no such child keeps the amount as their own income. The inputs don't say "
        "which child a payment is for, whether it is for a child who has died "
        "or left, or whether a couple's child is only one spouse's."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0500830420",
        "https://www.ecfr.gov/current/title-20/section-416.1121#p-416.1121(b)",
    )

    def formula(person, period, parameters):
        support = person("child_support_received", period)
        if not np.any(support):
            return support
        child = _ssi_child(person, period, parameters)
        unlinked_child = child & ~has_parent_ids(person, period)
        # The head needs no own_children_in_household. The tax-unit spouse
        # role isn't enough, because the model gives it to the second adult
        # when roles aren't entered, and that can be a grown child.
        head = person("is_tax_unit_head", period)
        married_to_head = (
            person("is_tax_unit_spouse", period)
            & (person.marital_unit.nb_persons() == 2)
            & (_ssi_spouse_index(person, period) >= 0)
        )
        presumed_parent = head | married_to_head | unlinked_parent(person, period)
        children = linked_child_count(person, period, child) + (
            presumed_parent * person.tax_unit.sum(unlinked_child)
        )
        moves = ~child & (children > 0)
        per_child = where(moves, support / max_(children, 1), 0)

        first, second = co_resident_parent_indices(person, period)
        from_linked = where(first >= 0, per_child[np.maximum(first, 0)], 0) + where(
            second >= 0, per_child[np.maximum(second, 0)], 0
        )
        from_unlinked = person.tax_unit.sum(per_child * presumed_parent)
        received = child * from_linked + unlinked_child * from_unlinked
        return where(moves, 0, support) + received
