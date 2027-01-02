from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.gov.states._newest_entry import newest_entry
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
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
        "paid $0."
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
    """Whether only a parent or a couple and their children under 18 live here.

    FITAP has to count all of them (LAC 67:III.1203, C-120-FITAP). A pupil of 18 or
    another relative may be left out of the grant, so other homes don't pass. The
    children of a home without parent ids are taken for the adults' own, unless
    an entry speaks against it.
    """
    person = spm_unit.members
    year = period.this_year
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    child = person("age", year) < limit.non_student
    unit = spm_unit.members_entity_id

    def lives_here(row):
        return (row >= 0) & ~child[row] & (unit[row] == unit)

    first, second = co_resident_parent_indices(person, year)
    names_one = lives_here(first) | lives_here(second)
    names_both = lives_here(first) & lives_here(second)
    married = ~child & lives_here(person("ssi_co_resident_spouse_index", year))
    adults = spm_unit.sum(~child)
    children = spm_unit.sum(child)
    couple = (spm_unit.sum(married) == 2) | spm_unit.any(child & names_both)

    has_ids = has_parent_ids(person, year)
    ids_entered = spm_unit.project(spm_unit.any(child & has_ids))
    reports_count = reported(person, "own_children_in_household", year)
    counts_all = person("own_children_in_household", year) >= spm_unit.project(children)
    says_not_theirs = (
        (reported(person, "is_parent", year) & ~person("is_parent", year))
        | newest_entry(person, "is_grandparent_raising_grandchild", year)
        | (reports_count & ~counts_all)
    )
    # Both unmarried parents can identify the family by counting every child.
    all_count = spm_unit.all(child | (reports_count & counts_all & ~says_not_theirs))
    couple |= all_count
    # A count can fill a missing link, but cannot displace two named parents.
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    own_child = names_one | ~ids_entered | (spm_unit.project(all_count) & ~both_named)
    own_child &= newest_entry(person, "is_related_to_head_or_spouse", year)
    own_child &= ~newest_entry(person, "is_in_foster_care", period)
    return (
        ((adults == 1) | ((adults == 2) & couple))
        & spm_unit.all(own_child | ~child)
        & spm_unit.any(~child & ~says_not_theirs)
        # An ineligible noncitizen isn't in the grant.
        & spm_unit.all(person("is_citizen_or_legal_immigrant", year))
    )
