import numpy as np
from policyengine_core.periods import period as to_period

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


def annual_entry(entity, name, year):
    """Identify supplied rows of a calculated input, including repeated axes."""
    sim = entity.simulation
    if not has_input_for_period(sim, name, year):
        return np.zeros(entity.count, dtype=bool)
    situation = (
        getattr(sim, "situation_input", None)
        or getattr(sim, "_ltss_builder_input", None)
        or {}
    )
    default = (
        getattr(sim, "_ltss_builder_default_period", None) or sim.default_input_period
    )
    rows = []
    for record in situation.get(entity.entity.plural, {}).values():
        value = (record or {}).get(name)
        values = value if isinstance(value, dict) else {default: value}
        rows.append(
            any(
                entry is not None
                and key is not None
                and (to_period(key).contains(year) or year.contains(to_period(key)))
                for key, entry in values.items()
            )
        )
    points = 1
    for group in situation.get("axes") or []:
        if group:
            points *= group[0]["count"]
        for axis in group:
            if axis["name"] == name and to_period(axis.get("period", default)).contains(
                year
            ):
                rows[axis.get("index", 0)] = True
    if not any(rows):
        # A flat array or a later set_input supplies every row.
        return np.ones(entity.count, dtype=bool)
    missing = entity.count // points - len(rows)
    return np.tile(rows + [False] * missing, points)


def reported_caretaker(person, year):
    """Only an explicit home-maintenance answer overrides the child proxy."""
    name = "me_tanf_minor_maintains_home"
    supplied = annual_entry(person, name, year)
    if not np.any(supplied):
        return supplied
    return supplied & person(name, year)


def spouse_in_unit(person, period, member):
    """Identify a filer whose spouse participates in this home."""
    year = period.this_year
    # A marital unit holds a married couple. Tax roles can pair adults who
    # aren't married, and a couple can file two returns.
    couple = person.marital_unit.nb_persons() == 2
    filer = person("is_tax_unit_head_or_spouse", year)
    adult = person("age_in_month", period) >= 18
    first, second = co_resident_parent_indices(person, year)
    index = np.arange(person.count)
    units = person.spm_unit.reference_entity.members_entity_id
    paired = np.zeros(person.count, dtype=bool)
    for other in group_member_indices(person.marital_unit):
        parent = (first == other) | (second == other)
        child = (first[other] == index) | (second[other] == index)
        paired |= (
            (other >= 0)
            & (units == units[other])
            & member[other]
            & adult[other]
            & filer[other]
            & (other != index)
            & couple
            & ~parent
            & ~child
        )
    return adult & filer & paired


def returns_with_shared_needs(person, period, units, member, supported):
    """Join the returns of two participating parents of a supported child."""
    returns = person.tax_unit.reference_entity.members_entity_id.copy()
    first, second = co_resident_parent_indices(person, period.this_year)
    shared = (
        supported
        & person("me_tanf_is_dependent_child", period)
        & (first >= 0)
        & (second >= 0)
        & member[first]
        & member[second]
        & (units[first] == units)
        & (units[second] == units)
        & (returns[first] != returns[second])
    )
    for child in np.flatnonzero(shared):
        kept, joined = returns[first[child]], returns[second[child]]
        returns[(units == units[child]) & (returns == joined)] = kept
    return returns


def support_groups(person, period, group, member, supported, adult, moves):
    """Assign one need to each supported person and identify the payers."""
    year = period.this_year
    partner = supported & spouse_in_unit(person, period, member)
    # Charge the need of a spouse who `moves` to the participating spouse's
    # return, even when the two file separately. Nobody else owes that need.
    other_group = person.marital_unit.sum(group) - group
    partner_group = np.where(partner & moves, other_group, group).astype(int)
    spouse = np.bincount(partner_group, partner, minlength=np.max(group) + 1) > 0
    married = person.marital_unit.any(partner) & ~partner
    dependent = person("me_tanf_is_dependent_child", period)
    caretaker = adult & is_parent_of_child_in_spm_unit(person, year, dependent)
    child = supported & ~partner & dependent & ~caretaker
    filer = person("is_tax_unit_head_or_spouse", year)
    payer = adult & member
    units = person.spm_unit.reference_entity.members_entity_id
    # Named parents take precedence over whoever claims the child. The
    # parent must participate and live in this SPM unit. Two participating
    # parents share one group even if they file separately.
    named = has_parent_ids(person, year)
    first, second = co_resident_parent_indices(person, year)
    linked = np.zeros(person.count, dtype=bool)
    duties = np.zeros(person.count, dtype=int)
    child_group = np.full(person.count, -1, dtype=int)
    for parent in (first, second):
        match = child & (parent >= 0) & payer[parent] & (units[parent] == units)
        assign = match & (child_group < 0)
        child_group[assign] = group[parent[assign]]
        duty = match & (group[parent] == child_group)
        linked[parent[duty]] = True
        duties += duty

    # For a child without ids, prefer known parents on this return. Where
    # the entries give no further relationship, retain the established
    # head/spouse proxy, excluding a grandparent raising a grandchild.
    known = possible_parent(person, year)
    fallback = filer & ~person("is_grandparent_raising_grandchild", year)
    parent = payer & np.where(np.bincount(group, known)[group] > 0, known, fallback)
    related = person("is_related_to_head_or_spouse", year)
    unnamed = child & ~named & related & (np.bincount(group, parent)[group] > 0)
    child_group[unnamed] = group[unnamed]
    responsible = (
        linked
        | (parent & (np.bincount(group, unnamed)[group] > 0))
        | (married & spouse[group])
    )
    children = np.bincount(child_group[child_group >= 0], minlength=spouse.size)
    # Named parents, and whoever files with them, support the child. A child
    # without IDs counts for each parent here, and one with a blank ID also for
    # whoever claims the child.
    returns = person.tax_unit.reference_entity.members_entity_id
    id_1, id_2 = person("parent_1_id", year), person("parent_2_id", year)
    complete = (id_1 != 0) & (id_2 != 0)
    own_children = np.zeros(person.count, dtype=int)
    for other in group_member_indices(person.spm_unit):
        claims = returns[other] == returns
        own = ~named[other] | (~complete[other] & claims)
        for parent in (first[other], second[other]):
            own |= (parent >= 0) & (returns[parent] == returns)
        own_children += (other >= 0) & (child_group[other] == group) & own
    # Rule 120A IV B(4)(a), E(5). Without a supported spouse, limit two parents
    # on separate returns to their own children only if one of two children is
    # shared and the other has a single parent here. A blank or repeated ID
    # doesn't say that the other parent lives elsewhere.
    shared = (duties == 2) & (returns[first] != returns[second])
    single = (duties == 1) & complete & (id_1 != id_2) & ((first < 0) | (second < 0))
    split = (
        (children == 2)
        & ~spouse
        & (np.bincount(group, payer) == 2)
        & (np.bincount(child_group[shared], minlength=spouse.size) == 1)
        & (np.bincount(child_group[single], minlength=spouse.size) == 1)
    )
    own_only = spouse | split
    # A spouse whose need stays on their own return adds nothing here.
    married = married & spouse[group]
    return responsible, children, spouse, own_children, married, own_only


def annual_child_support(spm_unit, period):
    """Rule 120A IV D(7). Support belongs to the child, even if paid to a parent."""
    person = spm_unit.members
    year = period.this_year
    support = person("child_support_received", year).astype(float)
    member = person("me_tanf_is_assistance_unit_member", period)
    if np.all(member):
        return spm_unit.sum(support)
    # Leave retained receipts and claims spanning different grants in place.
    units = spm_unit.members_entity_id
    grant_share = np.zeros(spm_unit.count)
    share = person("child_support_for_beneficiary", year).astype(float)
    holder_id = person("child_support_holder_id", year)
    share_cents = np.rint(share * 100)
    claimed = np.zeros(person.count, dtype=bool)
    if np.any(share_cents > 0):
        retained = person("child_support_retained", year).astype(float)
        available = np.rint(support * 100) - np.maximum(np.rint(retained * 100), 0)
        ids = person("person_id", year)
        holder = np.zeros(person.count, dtype=int)
        matches = np.zeros(person.count, dtype=int)
        same_grant = np.ones(person.count, dtype=bool)
        for other in group_member_indices(person.household):
            match = (
                (share_cents > 0)
                & (other >= 0)
                & (other != np.arange(person.count))
                & np.where(
                    holder_id == 0,
                    available[other] >= share_cents,
                    ids[other] == holder_id,
                )
            )
            same_grant &= ~match | (
                member[other] & ((matches == 0) | (units[holder] == units[other]))
            )
            holder[match] = other[match]
            claimed[other[match]] = True
            matches += match
        cents = np.where(matches == 1, share_cents, 0)
        total = np.bincount(holder, weights=cents, minlength=person.count)
        excluded = np.bincount(holder, weights=cents * ~member, minlength=person.count)
        support -= np.where(total <= available, excluded / 100, 0)
        # The exact payee doesn't affect the grant when every possible
        # payee is a member of it. Reserve identified claims first.
        pooled = (holder_id == 0) & (matches > 1) & same_grant
        if np.any(pooled & ~member):
            grants = units[holder[pooled]]
            requested = np.bincount(
                grants, weights=share_cents[pooled], minlength=spm_unit.count
            )
            outside = np.bincount(
                grants,
                weights=(share_cents * ~member)[pooled],
                minlength=spm_unit.count,
            )
            remaining = spm_unit.sum(np.maximum(available - total, 0) * member)
            grant_share = np.where(requested <= remaining, outside / 100, 0)
    child = person("me_tanf_is_dependent_child", period)
    # A student may also be a parent. Only look for an included child on
    # that student's own return in this SPM unit, or a child linked by id.
    filer = person("is_tax_unit_head_or_spouse", year)
    included = member & child & ~filer
    parent = is_parent_of_child_in_spm_unit(person, year, included)
    unnamed = included & ~has_parent_ids(person, year)
    for other in group_member_indices(person.tax_unit):
        parent |= filer & (other >= 0) & (units[other] == units) & unnamed[other]
    # Rule 120A IV D(7). A child aging out keeps their own receipts.
    # Preserve the treatment of excluded adults and other children's payees.
    outside_adult = (
        (person("age_in_month", period) >= 18)
        & ~filer
        & ~person("me_tanf_excluded_from_assistance_group", period)
        & ~person("receives_ssi", period)
        & (person("ssi", period) <= 0)
        & ~claimed
    )
    counted = member | parent | (~child & ~outside_adult)
    return spm_unit.sum(np.where(counted, support, 0)) - grant_share
