from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)


def allocate_support(person, period, support, excluded):
    """Share the excluded parent's receipts among their minor children at home."""
    if not np.any(excluded & (support > 0)):
        return support
    year = period.this_year
    child = person("is_child", year)
    unlinked = child & ~has_parent_ids(person, year)
    # Use the same fallback as SSI for children without parent IDs.
    spouse = (
        person("is_tax_unit_spouse", year)
        & (person.marital_unit.nb_persons() == 2)
        & (_ssi_spouse_index(person, year) >= 0)
    )
    parent = person("is_tax_unit_head", year) | spouse | unlinked_parent(person, year)
    count = linked_child_count(person, year, child) + parent * person.tax_unit.sum(
        unlinked
    )
    moves = excluded & ~child & (count > 0) & (support > 0)
    share = where(moves, support.astype(np.float64) / max_(count, 1), 0)
    first, second = co_resident_parent_indices(person, year)
    linked = where(first >= 0, share[np.maximum(first, 0)], 0) + where(
        second >= 0, share[np.maximum(second, 0)], 0
    )
    return (
        where(moves, 0, support)
        + child * linked
        + unlinked * person.tax_unit.sum(share * parent)
    )


class tanf_child_support_income(Variable):
    value_type = float
    entity = Person
    label = "Child support attributed to each person for TANF when SSI recipients are excluded"
    documentation = (
        "Support entered for a parent receiving SSI is shared equally among "
        "their children under 18 at home. With no identifiable minor child "
        "the amount stays with the recipient. State rules determine which "
        "payments count and when."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=7"
    )

    def formula(person, period, parameters):
        support = person("child_support_received", period)
        if not np.any(support):
            return support
        ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        return allocate_support(person, period, support, ssi)
