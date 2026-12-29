from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.ccap.eligibility.az_ccap_eligible import (
    assisted_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def family_selection(person, year, candidates, designated, limit, selected):
    """Apply R6-5-4914(D) only where every competing child has a local parent."""
    unit = person.spm_unit
    crowded = unit.sum(candidates) > limit
    if not np.any(crowded):
        return selected
    units = unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    first = where(units[first] == units, first, -1)
    second = where(units[second] == units, second, -1)
    missing = candidates & (first < 0) & (second < 0)
    children = np.flatnonzero(candidates & crowded & ~unit.any(missing))
    if not children.size:
        return selected

    # A named parent can be a minor. Link parents through children in
    # common and through couples, including stepfamilies on two returns.
    marital = person.marital_unit
    marriages = marital.reference_entity.members_entity_id
    paired = marital.nb_persons() == 2
    returns = person.tax_unit.reference_entity.members_entity_id
    spouses = person.tax_unit("cohabitating_spouses", year)
    p1 = person("parent_1_id", year)
    p2 = person("parent_2_id", year)
    household = person.household
    homes = household.reference_entity.members_entity_id
    head = person("is_household_head", year)
    spouse = person("is_household_spouse", year)
    unique_roles = (household.sum(head) == 1) & (household.sum(spouse) == 1)
    counts = person("own_children_in_household", year)
    linked = linked_child_count(person, year)
    open_slot = (p1 == 0) | (p2 == 0)
    vacancies = (p1 == 0).astype(int) + (p2 == 0)
    available = household.sum(vacancies)
    # A full pair of IDs leaves room only for the parents it names.
    capacity = household.sum(open_slot) + linked_child_count(person, year, ~open_slot)
    residents = household.nb_persons()
    age = person("age", year)
    positions = unit.reference_entity.members_position
    # Only visit the small set of oversubscribed applications. A parent
    # appearing in multiple pairs connects all of their children.
    applications = {}
    for child in children:
        applications.setdefault(units[child], []).append(child)
    for applicants in applications.values():
        groups = {}
        for child in applicants:
            parents = [p for p in (first[child], second[child]) if p >= 0]
            for parent in parents:
                groups.setdefault(parent, {parent})
            if len(parents) == 2:
                join_parents(groups, *parents)
        for left in groups:
            for right in groups:
                if left >= right:
                    continue
                married = paired[left] and marriages[left] == marriages[right]
                filing_apart = (
                    returns[left] != returns[right] and spouses[left] and spouses[right]
                )
                same_home = homes[left] == homes[right]
                household_couple = (
                    same_home
                    and unique_roles[left]
                    and (
                        (head[left] and spouse[right]) or (head[right] and spouse[left])
                    )
                )
                # R6-5-4914(D): even someone outside this application or
                # SPM unit could be a child of both parents. Allow two
                # counts per such resident and one per competing child.
                shared = False
                if same_home and counts[left] and counts[right]:
                    others = residents[left] - 2
                    competing = np.count_nonzero(homes[applicants] == homes[left])
                    competing -= int(candidates[left]) + int(candidates[right])
                    slots = int(open_slot[left]) + int(open_slot[right])
                    # A third parent can leave only one slot for this pair.
                    free = available[left] - vacancies[left] - vacancies[right]
                    extra = counts[left] - linked[left] + counts[right] - linked[right]
                    shared = (
                        linked[left] <= counts[left] <= capacity[left] - slots
                        and linked[right] <= counts[right] <= capacity[right] - slots
                        and extra <= free
                        and counts[left] + counts[right] > 2 * others - competing
                    )
                if not (married or filing_apart or household_couple or shared):
                    continue
                # Inferred marital units can pair relatives on one return.
                siblings = ({p1[left], p2[left]} & {p1[right], p2[right]}) - {0}
                if (
                    siblings
                    or left in (first[right], second[right])
                    or right in (first[left], second[left])
                ):
                    continue
                join_parents(groups, left, right)
        families = {}
        for child in applicants:
            parent = max(first[child], second[child])
            families.setdefault(min(groups[parent]), []).append(child)
        for family in families.values():
            if np.count_nonzero(designated[family]) == limit:
                selected[family] = designated[family]
            else:
                family.sort(key=lambda i: (age[i], positions[i]))
                selected[family] = np.arange(len(family)) < limit
    return selected


def join_parents(groups, left, right):
    family = groups[left] | groups[right]
    for parent in family:
        groups[parent] = family


class az_ccap_assisted_child(Variable):
    value_type = bool
    entity = Person
    label = "Child selected for Arizona Child Care Assistance"
    definition_period = MONTH
    defined_for = StateCode.AZ
    documentation = (
        "For more than six children in care, enter az_ccap_transitional_child_care "
        "for former participants or receives_tanf for a working parent receiving "
        "Cash Assistance. Otherwise use az_ccap_designated_child for the family's "
        "six choices. For two families in one SPM unit, give every competing child "
        "a resident parent_1_id or parent_2_id matching a person_id. Include both "
        "parents for a shared child if counts could include other residents. "
        "Under R6-5-4914(D) and R6-5-4918(D), spouses can share a marital "
        "unit or use unique household head and spouse roles across returns. "
        "In the 2026 examples, these roles reduce annual aid by $12,960 for "
        "eight children and conclusive overlap by $6,480 for seven. Income "
        "and activity tests still apply to the entire SPM unit."
    )
    reference = (
        "https://www.azleg.gov/ars/46/00803.htm",
        # R6-5-4918(D), PDF pages 36-37.
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=36",
    )

    def formula(person, period, parameters):
        limit = parameters(
            period
        ).gov.states.az.hhs.ccap.eligibility.max_assisted_children
        spm_unit = person.spm_unit
        eligible_child = assisted_children(
            spm_unit.reference_entity, period
        ) & spm_unit("az_ccap_eligible", period)
        exempt = spm_unit("az_ccap_categorically_eligible", period) | spm_unit(
            "az_ccap_transitional_child_care", period
        )
        # Foster referrals do not use a place on the parent's separate application.
        foster = person("is_in_foster_care", period)
        candidates = eligible_child & ~foster
        designated = candidates & person("az_ccap_designated_child", period)
        complete_designation = spm_unit.sum(designated) == limit
        age = person("age", period.this_year)
        # R6-5-4918(D)(2)-(3): use a full family designation or the youngest children.
        youngest = person.get_rank(spm_unit, age, condition=candidates) < limit
        selected = where(complete_designation, designated, youngest)
        selected = family_selection(
            person, period.this_year, candidates, designated, limit, selected
        )
        return eligible_child & (foster | exempt | selected)
