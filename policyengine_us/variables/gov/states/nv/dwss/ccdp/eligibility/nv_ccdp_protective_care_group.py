from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class nv_ccdp_protective_care_group(Variable):
    value_type = int
    entity = Person
    label = "Nevada CCDP foster or CPS placement group (zero for other members)"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=43",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=42",
    )

    def formula_2024_07_01(person, period, parameters):
        year = period.this_year
        foster = person("is_in_foster_care", period)
        protective = person("receives_or_needs_protective_services", year)
        p = parameters(period).gov.states.nv.dwss.ccdp.eligibility
        dependent = _eligibility_age(person, period) < p.special_needs_child_age_limit
        flagged = dependent & (foster | protective)
        if not np.any(flagged):
            return np.zeros(person.count, dtype=int)

        parents = np.stack((person("parent_1_id", year), person("parent_2_id", year)))
        unit = person.spm_unit.reference_entity
        unit_of = unit.members_entity_id
        first, second = co_resident_parent_indices(person, year)
        # A parent in another SPM unit of the home isn't at home for this purpose.
        first_absent = (first < 0) | (unit_of[first] != unit_of)
        second_absent = (second < 0) | (unit_of[second] != unit_of)
        # Missing IDs do not establish a placement, even for siblings.
        without_parent = np.any(parents != 0, axis=0) & first_absent & second_absent
        placed = flagged & (foster | without_parent)
        candidate = dependent & (foster | without_parent) & person.spm_unit.any(placed)
        group = np.arange(person.count)

        # Either parent ID can connect siblings, including when the parent is
        # absent. Scope each link to the SPM unit and join through half-siblings.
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
        groups = where(has_placement[group], group + 1, 0)
        served, teen = child_of_foster_teen(person, period, parameters)
        return where(served, groups[teen], groups)


def certificate_age(person, period, age):
    # 45 CFR 98.21(a), MS 210 and 211: a birthday cannot end an open
    # certificate. Only an entered December age can establish a January birthday.
    january = period.this_year.first_month
    earliest = min_(age, each_age_in_month(person, january))
    december = january.offset(-1)
    entered = reported(person, "monthly_age", december) | reported(
        person, "age_in_month", december
    )
    if np.any(entered):
        prior = each_age_in_month(person, december)
        return where(entered, min_(earliest, prior), earliest)
    return earliest


def _eligibility_age(person, period):
    age = each_age_in_month(person, period)
    certified = person.spm_unit("nv_ccdp_in_certification_period", period)
    return where(certified, certificate_age(person, period, age), age)


def foster_parent_is_minor(person, period, parameters):
    p = parameters(period).gov.states.nv.dwss.ccdp.eligibility
    return _eligibility_age(person, period) < p.foster_minor_parent_age_limit


def child_of_foster_teen(person, period, parameters):
    # MS 216.4.3.1: the child of a minor parent in foster care is served with
    # the parent. Returns these children and the row of their parent.
    year = period.this_year
    p = parameters(period).gov.states.nv.dwss.ccdp.eligibility
    foster = person("is_in_foster_care", period)
    # Keep the annual foster group when the parent turns 18. Activity
    # and the school wage exemption use the parent's monthly age.
    teen = foster & (
        person("is_child", year)
        | foster_parent_is_minor(person, period, parameters)
        | (
            each_age_in_month(person, year.first_month)
            < p.foster_minor_parent_age_limit
        )
    )
    units = person.spm_unit.reference_entity.members_entity_id
    row = np.full(person.count, -1)
    for parent in co_resident_parent_indices(person, year):
        named = (parent >= 0) & (units[parent] == units) & teen[parent]
        row = np.where((row < 0) & named, parent, row)
    dependent = _eligibility_age(person, period) < p.special_needs_child_age_limit
    return dependent & ~foster & (row >= 0), row


def nv_ccdp_child_in_month(person, period, parameters):
    p = parameters(period).gov.states.nv.dwss.ccdp.eligibility
    year = period.this_year
    extended = (
        person("has_developmental_delay", year)
        | person("is_disabled", year)
        | (person("is_under_court_supervision", year) & p.court_supervision_extension)
    )
    limit = where(extended, p.special_needs_child_age_limit, p.child_age_limit)
    return (_eligibility_age(person, period) < limit) & person(
        "is_ccdf_immigration_eligible_child", year
    )
