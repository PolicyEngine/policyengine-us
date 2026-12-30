from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


class ssi_has_ineligible_resident_parent(Variable):
    value_type = bool
    entity = Person
    label = "Has an SSI-ineligible resident parent"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1160#p-416.1160(d)",
        "https://www.ecfr.gov/current/title-20/section-416.1165",
    )

    def formula(person, period, parameters):
        ineligible = person("is_ssi_ineligible_parent", period)
        # A child count cannot say which child belongs to the parent.
        fallback = person.tax_unit.any(ineligible)
        linked = has_parent_ids(person, period)
        if not np.any(linked):
            return fallback

        spouse = _ssi_spouse_index(person, period)
        qualifying = ineligible | ((spouse >= 0) & ineligible[np.maximum(spouse, 0)])
        first, second = co_resident_parent_indices(person, period)
        resident = ((first >= 0) & qualifying[np.maximum(first, 0)]) | (
            (second >= 0) & qualifying[np.maximum(second, 0)]
        )

        # 0 means unknown, so one ID leaves the other parent open.
        # The test for the whole return then decides.
        one = person("parent_1_id", period)
        two = person("parent_2_id", period)
        # The IDs may name an absent parent and that parent's spouse, while the
        # other parent lives at home. So the child counts have to agree too: each
        # adult on the return reports own children, and as many children at home
        # name that adult. A count left out reads as 0 and settles nothing.
        counts = person("own_children_in_household", period)
        open_count = ~person("is_child", period) & (
            (counts == 0) | (counts != linked_child_count(person, period))
        )
        settled = (
            (one != 0) & (two != 0) & (one != two) & ~person.tax_unit.any(open_count)
        )
        return resident | (fallback & ~settled)
