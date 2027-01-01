from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def allocate_support(
    person, period, support, eligible_holder=None, mixed=None, in_group=None
):
    """Move each validated annual share of a holder's receipts, including monthly components."""
    year = period.this_year
    requested = person("child_support_for_beneficiary", year).astype(np.float64)
    if not np.any(requested > 0):
        return support
    receipts = person("child_support_received", year).astype(np.float64)
    retained = max_(person("child_support_retained", year).astype(np.float64), 0)
    holder_id = person("child_support_holder_id", year)
    ids = person("person_id", year)
    first, second = co_resident_parent_indices(person, year)
    linked = has_parent_ids(person, year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    own = np.arange(person.count)
    holder = np.zeros(person.count, dtype=int)
    matches = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        # Without a named holder require a unique co-resident parent, or
        # a unique payee in the same tax unit when parent links are missing.
        related = where(
            linked, (first == member) | (second == member), tax_unit == tax_unit[member]
        )
        match = (
            (member >= 0)
            & (member != own)
            & where(
                holder_id != 0,
                ids[member] == holder_id,
                related & (receipts[member] > 0),
            )
        )
        holder = where(match, member, holder)
        matches += match
    # Reject all claims on an overdrawn holder, independently of row order.
    amount = where((matches == 1) & (requested > 0), requested, 0)
    total = np.bincount(holder, weights=amount, minlength=person.count)
    # Stored shares and receipts can differ by a fraction of a cent.
    valid = (receipts > 0) & (np.round(total, 2) <= np.round(receipts - retained, 2))
    if eligible_holder is not None:
        valid &= eligible_holder
        amount *= person("is_child", year)
    if mixed is not None:
        # Annual shares do not identify which type of support each child gets.
        grouped = np.bincount(holder, weights=amount * in_group, minlength=person.count)
        valid &= ~mixed | (np.round(grouped, 2) == np.round(receipts, 2))
    fraction = np.divide(
        amount, receipts[holder], out=np.zeros_like(amount), where=valid[holder]
    )
    moved = support[holder] * fraction
    transferred = np.bincount(holder, weights=moved, minlength=person.count)
    remaining = support - min_(transferred, max_(support, 0))
    return (remaining + moved).astype(support.dtype)


class ssi_child_support_income(Variable):
    value_type = float
    entity = Person
    label = "Child support attributed to the beneficiary for SSI"
    documentation = (
        "Gross support before the absent-parent exclusion. Only explicit "
        "beneficiary amounts move. Unknown, ambiguous and overdrawn amounts "
        "stay with the recipient, including support retained after a child's death."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0500830420"

    def formula(person, period, parameters):
        return allocate_support(
            person, period, person("child_support_received", period)
        )
