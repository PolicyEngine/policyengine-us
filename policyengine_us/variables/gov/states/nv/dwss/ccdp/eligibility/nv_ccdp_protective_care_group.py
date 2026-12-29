from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class nv_ccdp_protective_care_group(Variable):
    value_type = int
    entity = Person
    label = "Nevada CCDP foster or CPS placement group (zero for other members)"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=43"

    def formula_2024_07_01(person, period, parameters):
        year = period.this_year
        foster = person("is_in_foster_care", period)
        protective = person("receives_or_needs_protective_services", year)
        p = parameters(period).gov.states.nv.dwss.ccdp.eligibility
        dependent = person("age_in_month", period) < p.special_needs_child_age_limit
        flagged = dependent & (foster | protective)
        if not np.any(flagged):
            return np.zeros(person.count, dtype=int)

        first, second = co_resident_parent_indices(person, year)
        without_parent = (first < 0) & (second < 0)
        # Treat a linked co-resident parent as a return to the traditional
        # household for CPS. The foster flag identifies a formal placement.
        placed = flagged & (foster | without_parent)
        unit = person.spm_unit.reference_entity
        candidate = dependent & (foster | without_parent) & person.spm_unit.any(placed)
        group = np.arange(person.count)

        # Either parent ID can connect siblings, including when the parent is
        # absent. Scope each link to the SPM unit and join through half-siblings.
        parents = np.stack((person("parent_1_id", year), person("parent_2_id", year)))
        slot, sibling = np.nonzero((parents != 0) & candidate)
        if sibling.size:
            keys = np.column_stack(
                (unit.members_entity_id[sibling], parents[slot, sibling])
            )
            unique_keys, link = np.unique(keys, axis=0, return_inverse=True)
            while True:
                by_parent = np.full(len(unique_keys), person.count)
                np.minimum.at(by_parent, link, group[sibling])
                joined = group.copy()
                np.minimum.at(joined, sibling, by_parent[link])
                if np.array_equal(joined, group):
                    break
                group = joined

        has_placement = np.zeros(person.count, dtype=bool)
        has_placement[group[placed]] = True
        return where(has_placement[group], group + 1, 0)


def nv_ccdp_child_in_month(person, period, parameters):
    # MS 210, 211 and 214: apply the age limit in the month of care.
    p = parameters(period).gov.states.nv.dwss.ccdp.eligibility
    year = period.this_year
    extended = (
        person("has_developmental_delay", year)
        | person("is_disabled", year)
        | (person("is_under_court_supervision", year) & p.court_supervision_extension)
    )
    limit = where(extended, p.special_needs_child_age_limit, p.child_age_limit)
    return (person("age_in_month", period) < limit) & person(
        "is_ccdf_immigration_eligible_child", year
    )
