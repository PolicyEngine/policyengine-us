from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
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

        # An unresolved id normally names an absent parent. If it matches
        # someone at home but cannot resolve uniquely, keep the proxy.
        one = person("parent_1_id", period)
        two = person("parent_2_id", period)
        unresolved_one = (one != 0) & (first < 0)
        unresolved_two = (two != 0) & (two != one) & (second < 0)
        if np.any(unresolved_one | unresolved_two):
            ids = person("person_id", period)
            for member in household_member_indices(person):
                member_id = ids[np.maximum(member, 0)]
                conflict = (unresolved_one & (one == member_id)) | (
                    unresolved_two & (two == member_id)
                )
                linked = linked & ~((member >= 0) & conflict)

        # A single distinct ID leaves the other parent unknown. All-zero
        # counts are also the default when nobody supplied a count.
        one_parent_named = (one == 0) | (two == 0) | (one == two)
        counts = person("own_children_in_household", period)
        filled_in = person.household.any(counts > 0)
        open_parent = ineligible & (
            (counts > linked_child_count(person, period)) | ~filled_in
        )
        return where(
            linked,
            resident | (one_parent_named & person.tax_unit.any(open_parent)),
            fallback,
        )
