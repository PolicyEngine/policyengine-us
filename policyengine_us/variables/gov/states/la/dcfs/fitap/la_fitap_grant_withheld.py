from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.gov.states._newest_entry import newest_entry
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    _parent_indices,
)


class la_fitap_grant_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Louisiana FITAP family whose grant isn't paid"
    documentation = (
        "Whether the family is eligible for FITAP and takes it up, but its grant is "
        "below the $10 minimum. Entries of is_tanf_enrolled and then of "
        "takes_up_tanf_if_eligible decide whether it gets aid. Without them an "
        "entered payment of $0 means that it doesn't. A larger grant counts as not "
        "paid, because it is recouped or pending, when a parent or a couple who live "
        "only with their children under 18 enter that they are enrolled and were "
        "paid $0. An entry of la_fitap_outside_filing_unit settles whether "
        "SNAP counts that person as outside the FITAP grant."
    )
    definition_period = MONTH
    defined_for = "la_fitap_eligible"
    # B-641-1-FITAP: the unit is eligible, but no grant is paid.
    reference = "https://public.powerdms.com/LADCFS/documents/398921"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        amounts = ("tanf", "tanf_if_takes_up")
        ended = parameters(year).gov.hhs.tanf.abolish_tanf or _payment_decides(
            spm_unit, year, (), parameters, (*amounts, "la_fitap")
        )
        if ended:
            return spm_unit.filled_array(False, dtype=bool)
        # What is said about enrollment decides, then what is said about take-up.
        # Without either, an entered payment of $0 means no aid.
        # tanf_if_takes_up is only the amount that taking it up would bring.
        says_enrolled = reported(spm_unit, "is_tanf_enrolled", period)
        enrolled = spm_unit("is_tanf_enrolled", period)
        says_takes_up = reported(spm_unit, "takes_up_tanf_if_eligible", year)
        paid = reported(spm_unit, "la_fitap", period) | reported(spm_unit, "tanf", year)
        takes_up = spm_unit("takes_up_tanf_if_eligible", year) & (says_takes_up | ~paid)
        gets_fitap = where(says_enrolled, enrolled, takes_up)
        below_minimum = gets_fitap & (spm_unit("la_fitap", period) == 0)
        # A larger grant isn't paid while it is recouped or its first payment is
        # pending. An enrolled family shows that with an entered payment of $0.
        entered_zero = reported(spm_unit, "tanf", year) & (spm_unit("tanf", year) == 0)
        unpaid = says_enrolled & enrolled & entered_zero
        if unpaid.any():
            unpaid &= _is_parents_with_their_children(spm_unit, period, parameters)
        return below_minimum | unpaid


def _is_parents_with_their_children(spm_unit, period, parameters):
    """Whether the entries show one adult or a couple with their own children.
    An eligible pregnant adult without children passes too.

    FITAP has to count parents, legal stepparents and their children under 18.
    Another relative may be left out of the grant, as may a pupil of 18
    (LAC 67:III.1203, C-120-FITAP).
    """
    person = spm_unit.members
    year = period.this_year
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age", year)
    child = age < limit.non_student
    unit = spm_unit.members_entity_id

    def lives_here(row):
        return (row >= 0) & ~child[row] & (unit[row] == unit)

    # Resolve the same per-person entries that determine whether IDs were given.
    # A newer entry in another household can hide an older one in the annual rows.
    parent_1 = newest_entry(person, "parent_1_id", year)
    parent_2 = newest_entry(person, "parent_2_id", year)

    class ParentEntries:
        count = person.count

        def __call__(self, name, period):
            if name == "parent_1_id":
                return parent_1
            if name == "parent_2_id":
                return parent_2
            return person(name, period)

    first, second = _parent_indices(ParentEntries(), year, person.household)
    names_one = lives_here(first) | lives_here(second)
    names_both = lives_here(first) & lives_here(second)
    married = ~child & lives_here(person("ssi_co_resident_spouse_index", year))
    adults = spm_unit.sum(~child)
    children = spm_unit.sum(child)
    couple = (spm_unit.sum(married) == 2) | spm_unit.any(child & names_both)

    has_ids = (parent_1 != 0) | (parent_2 != 0)
    ids_entered = spm_unit.project(spm_unit.any(child & has_ids))
    reports_count = reported(person, "own_children_in_household", year)
    count = person("own_children_in_household", year)
    counts_all = count >= spm_unit.project(children)
    reports_parent = reported(person, "is_parent", year)
    parent = person("is_parent", year)
    raises_grandchild = newest_entry(person, "is_grandparent_raising_grandchild", year)
    says_not_theirs = (
        (reports_parent & ~parent) | raises_grandchild | (reports_count & ~counts_all)
    )
    can_confirm = (
        ~child & ~says_not_theirs & ~person("la_fitap_outside_filing_unit", period)
    )
    # Both unmarried parents can identify the family by counting every child.
    counts_children = reports_count & counts_all & can_confirm
    all_count = spm_unit.all(child | counts_children)
    oldest = spm_unit.max(where(child, 0, age))
    youngest = spm_unit.min(where(child, spm_unit.project(oldest), age))
    # With a larger gap the older one may be the other's parent, who can't be
    # in the grant (C-122-FITAP).
    close_in_age = (oldest - youngest < PARENT_AGE_GAP) & ~spm_unit.any(
        ~child & names_one
    )
    couple |= all_count & close_in_age
    # A count can fill a missing link, but cannot displace two named parents.
    both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    # One adult may be named by every child while the other counts them all.
    named = np.concatenate(
        [row[child & lives_here(row) & ~both_named] for row in (first, second)]
    )
    named_count = np.bincount(named, minlength=person.count)
    named_by_all = (named_count > 0) & (named_count == spm_unit.project(children))
    couple |= close_in_age & spm_unit.all(
        child | counts_children | (named_by_all & can_confirm)
    )
    # C-120 includes a legal stepparent even if they count no own children.
    stepparent = married & reports_count & (count == 0) & ~(reports_parent & ~parent)
    confirms = can_confirm & (married | spm_unit.project(adults == 1))
    may_be_theirs = spm_unit.project(spm_unit.any(confirms & reports_parent & parent))
    count_covers = all_count | spm_unit.any(married & counts_children)
    own_child = (
        (lives_here(first) & can_confirm[first])
        | (lives_here(second) & can_confirm[second])
        | (~ids_entered & may_be_theirs)
        | (spm_unit.project(count_covers) & ~both_named)
    )
    own_child &= newest_entry(person, "is_related_to_head_or_spouse", year)
    own_child &= ~newest_entry(person, "is_in_foster_care", period)
    return (
        ((adults == 1) | ((adults == 2) & couple))
        & spm_unit.all(own_child | ~child)
        & spm_unit.any(~child & ~says_not_theirs)
        & ((children == 0) | spm_unit.all(child | ~says_not_theirs | stepparent))
        # A relative's spouse is in the grant only if the relative is (C-122-FITAP).
        & ~spm_unit.any(raises_grandchild)
        # An ineligible noncitizen isn't in the grant.
        & spm_unit.all(person("is_citizen_or_legal_immigrant", year))
    )
