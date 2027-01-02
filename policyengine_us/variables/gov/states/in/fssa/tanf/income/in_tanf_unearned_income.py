from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import reported_false
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


participation = import_module(
    "policyengine_us.variables.gov.states.in.fssa.tanf.eligibility.in_tanf_is_participating_member"
)
nonrecipient = participation.nonrecipient
five_year_barred = participation.five_year_barred


# Imputations for a family in which nothing names a child's parent. Few mothers
# are this much older than a child, or have children this many years apart.
GRANDPARENT_AGE_GAP = 45
SIBLING_AGE_GAP = 20
# Without an entry, two adults this many years apart aren't taken for a couple or
# for the parents of one child.
PARTNER_AGE_GAP = 16


def _siblings(other, id1, id2):
    """Whether the entered parent ids give each person a parent of the other."""
    return ((id1 != 0) & ((id1 == id1[other]) | (id1 == id2[other]))) | (
        (id2 != 0) & ((id2 == id1[other]) | (id2 == id2[other]))
    )


def _parent_and_child(other, first, second):
    """Whether the entered parent ids make one the parent of the other."""
    row = np.arange(other.size)
    return (
        (first == other)
        | (second == other)
        | (first[other] == row)
        | (second[other] == row)
    )


def _partner_rows(person, year, age, related, claimed):
    """The row of each person's spouse in the unit, or -1.

    Entered marital units stand, and so does a couple that a tax role or a
    joint return names. Without them the model pairs two adults of a return by
    age. That guess can change with another home's entries, so each home is
    looked at by itself. Ages make no couple of relatives or of somebody
    entered as a dependent, and none of two people with far apart ages.
    """
    row = np.arange(person.count)
    unit = person.spm_unit.members_entity_id
    couples = couples_by_household(person.simulation)
    if couples is None:
        marital = person.marital_unit
        other = where(marital.nb_persons() == 2, marital.sum(row) - row, -1).astype(int)
        guessed = marital("is_couple_inferred_from_ages", year)
    else:
        # A chart repeats the people in the same order.
        rows, from_ages = couples
        start = row // len(rows) * len(rows)
        other = np.tile(rows, person.count // len(rows))
        other = where(other >= 0, other + start, -1)
        guessed = np.tile(from_ages, person.count // len(rows))
    together = (other >= 0) & (unit[other] == unit)
    close = np.abs(age - age[other]) < PARTNER_AGE_GAP
    likely = close & ~related(other) & ~claimed & ~claimed[other]
    return where(together & (~guessed | likely), other, -1)


class in_tanf_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Indiana TANF unearned income including deemed parental income"
    unit = USD
    defined_for = StateCode.IN
    reference = (
        # FSSA 3450.45.05, 3450.45.10.05 and 2885
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=43",
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=44",
        "https://www.in.gov/fssa/dfr/files/2800.pdf#page=38",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        participating = person("in_tanf_is_participating_member", period)
        unearned = person("tanf_gross_unearned_income", period)
        receipts = person("child_support_received", year).astype(np.float64)
        unearned = unearned + (
            person("tanf_child_support_income", period) - receipts / MONTHS_IN_YEAR
        )
        own = spm_unit.sum(where(participating, unearned, 0))

        # SSI recipients neither contribute income nor increase an allowance.
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        outside = ~participating & ~on_ssi
        if not outside.any():
            return own

        gov = parameters(period).gov
        # The first work expense and grant amounts are for October 1997.
        # Earlier months use them too.
        first_month = (1997, 10, 1)
        amounts = parameters("1997-10-01").gov if period.start < first_month else gov
        p = amounts.states["in"].fssa.tanf
        earned = person("tanf_gross_earned_income", period)
        after_expense = max_(earned - p.income.deductions.work_expense.amount, 0)
        # The federal age limit starts in July 2010. Earlier months use it too.
        dated = parameters("2010-07-01").gov if period.start < (2010, 7, 1) else gov
        limit = dated.hhs.tanf.cash.eligibility.age_limit.non_student
        minor = person("age", year) < limit
        # Use each child's links first. Without links, use the parent's
        # reported child count within the unit.
        child = minor & outside
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit.members_entity_id
        in_unit = minor & participating
        linked = linked_child_count(person, year, minor)
        parent = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            valid = in_unit & (index >= 0) & (unit[index] == unit)
            parent[index[valid]] = True
        age = person("age", year)
        id1 = person("parent_1_id", year)
        id2 = person("parent_2_id", year)
        free_slot = (id1 == 0) | (id2 == 0)
        # A count covering every open slot can identify the second parent
        # even when the first ID points outside the home. A grown child
        # could account for the count instead.
        open_count = person.spm_unit.sum(in_unit & free_slot)
        own_count = person("own_children_in_household", year)
        # FSSA 3215.05.15: a noncitizen without the needed status can't receive
        # TANF, parent or not. Nonreceipt shows a choice only for somebody who
        # could be on the grant, or who says they have no child here.
        can_receive = person("is_citizen_or_legal_immigrant", year) & ~five_year_barred(
            person, period, parameters
        )
        no_child = (own_count <= 0) & (
            reported(person, "own_children_in_household", year)
            | (reported(person, "is_parent", year) & ~person("is_parent", year))
        )
        declining = nonrecipient(person, period) & (can_receive | no_child)
        row = np.arange(person.count)
        without_ids = ~has_parent_ids(person, year)
        possible_grown = np.zeros(person.count, dtype=int)
        for member in group_member_indices(person.spm_unit):
            younger = age >= age[member] + PARENT_AGE_GAP
            names_parent = (first[member] == row) | (second[member] == row)
            possible_grown += (
                (member >= 0)
                & (~minor[member] | (declining & on_ssi[member]))
                & where(
                    declining,
                    names_parent
                    | (
                        free_slot[member]
                        & (first[member] < 0)
                        & (second[member] < 0)
                        & younger
                    ),
                    younger,
                )
            )
        # FSSA 3215.05.05 and 3215.05.10. A nonparent may decline.
        # A grown child can explain the count without making the caretaker
        # a parent of a child on the grant. Keep direct minor links above.
        entered_parent = (
            reported(person, "is_parent", year)
            & person("is_parent", year)
            & (possible_grown == 0)
        )
        infer_parent = ~declining | (own_count > possible_grown) | entered_parent
        parent |= (
            ~minor
            & (open_count > 0)
            & (own_count - linked >= open_count)
            & (own_count - linked > possible_grown)
        )
        parent |= (
            infer_parent
            & possible_parent(person, year)
            & person.spm_unit.any(in_unit & without_ids)
        )
        # One id that finds nobody at home doesn't name the parent who lives here.
        unnamed = free_slot & (first < 0) & (second < 0)
        # A blank slot can hide an unmarried parent. Compare each candidate
        # with the named parent, the sole reported parent, or the head of
        # this child's return. These age comparisons are imputations.
        head = person.tax_unit.max(
            where(person("is_tax_unit_head", year), row, -1)
        ).astype(int)
        # A default tax unit can span several homes. Its head and inferred
        # dependents are not reliable parent roles in another home.
        oldest = person.spm_unit.max(age)
        local = person.spm_unit.max(where(age == oldest, row, -1)).astype(int)
        missing_head = (head < 0) | (unit[head] != unit)
        head = where(missing_head, local, head)
        shared_return = person.tax_unit.min(unit) != person.tax_unit.max(unit)
        parent_row = person.spm_unit.max(where(parent, row, -1)).astype(int)
        one_parent = person.spm_unit.sum(parent) == 1
        anchor = where(first >= 0, first, second)
        anchor = where(without_ids & one_parent, parent_row, anchor)
        no_parent = unnamed & ~person.spm_unit.any(parent)
        anchor = where(no_parent, head, anchor)
        # A role worked out from ages can change with another home's entries, so
        # only an entry shows that an adult is a dependent.
        role = person("tax_unit_role_input", year)
        claimed = role == role.possible_values.DEPENDENT
        if has_input_for_period(person.simulation, "is_tax_unit_dependent", year):
            claimed = claimed | person("is_tax_unit_dependent", year)
        elsewhere = person("claimed_as_dependent_on_another_return", year)
        claimed = claimed | elsewhere

        def relatives(other):
            return _siblings(other, id1, id2) | _parent_and_child(other, first, second)

        partner = _partner_rows(person, year, age, relatives, claimed)
        open_child = in_unit & free_slot & (anchor >= 0) & (unit[anchor] == unit)
        presumed = np.zeros(person.count, dtype=bool)
        minor_parent = (
            minor
            & (age == oldest)
            & (
                age
                >= person.spm_unit.min(where(in_unit & free_slot, age, np.inf))
                + PARENT_AGE_GAP
            )
        )
        middle = np.zeros(person.count, dtype=bool)
        grandparent_home = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(person.spm_unit):
            other = anchor[member]
            siblings = _siblings(other, id1, id2)
            related = siblings | _parent_and_child(other, first, second)
            plausible = (
                (partner == other)
                | (
                    (age >= age[member] + PARENT_AGE_GAP)
                    & (np.abs(age - age[other]) < PARTNER_AGE_GAP)
                )
            ) & ~related
            # The spouse of the other parent comes before any third adult.
            plausible &= (partner[other] < 0) | (partner[other] == row)
            # If the child names only somebody who isn't at home, either adult
            # can be the parent who is. Then both count, as without any id.
            presumed |= (
                (member >= 0)
                & open_child[member]
                & ((no_parent[member] & (row == other)) | plausible)
            )
            # The head or oldest person can be the grandparent. A younger adult
            # then is the parent, or a spouse much younger than the head. Neither
            # tax nor marital units settle this, as they can be worked out from
            # ages, and in another way beside another home.
            grandparent = (age[other] - age[member] >= GRANDPARENT_AGE_GAP) & (
                partner != other
            )
            between = (
                (member >= 0)
                & open_child[member]
                & no_parent[member]
                & (age[other] - age >= PARTNER_AGE_GAP)
                & (
                    age - age[member]
                    >= where(grandparent, PARENT_AGE_GAP, SIBLING_AGE_GAP)
                )
                & ~siblings
            )
            middle |= between
            grandparent_home |= between & grandparent
        middle &= ~minor & ~claimed
        presumed &= minor_parent | (~minor & ~claimed)
        # A spouse can be a stepparent even when their own children
        # are all identified, or they report being a nonparent.
        unlinked_couple = (
            (presumed | middle)
            & outside
            & ~parent
            & ~elsewhere
            & ~grandparent_home
            & person.spm_unit.any(in_unit & no_parent)
        )
        # An entered count that the ids explain, grown children included, leaves
        # no other child.
        everyone = np.ones(person.count, dtype=bool)
        all_linked = linked_child_count(person, year, everyone)
        counted = (own_count <= 0) | (own_count > all_linked)
        presumed = (
            (presumed | middle)
            & counted
            & outside
            & ~parent
            & (linked == 0)
            & ~elsewhere
        )
        presumed &= ~(
            reported_false(person, "is_parent", year)
            & person.spm_unit.any(person("is_parent", year))
        )
        presumed &= infer_parent
        grandparent_home &= presumed
        # FSSA 3450.45.05: a parent's spouse, also when the parent is outside
        # the grant and the spouse isn't taken for the other parent. In the
        # absence of links use the participating spouse of a presumed parent,
        # but no grandparent whose grown child at home can be the parent.
        married = partner >= 0
        youngest = person.spm_unit.min(where(in_unit & free_slot, age, np.inf))
        grown_parent = ~minor & (age >= youngest + PARENT_AGE_GAP)
        has_grown_child = linked_child_count(person, year, grown_parent) > 0
        # Two absent parents leave no open slot, but FSSA 3450.45.05
        # still counts the spouse of the sole adult caretaker on the grant.
        absent = in_unit & ~free_slot & (first < 0) & (second < 0)
        caretaker = (
            participating
            & ~minor
            & (person.spm_unit.sum(participating & ~minor) == 1)
            & person.spm_unit.any(absent)
            & ~person.spm_unit.any(parent)
        )
        stepparent = (
            outside
            & ~minor
            & ~parent
            & married
            & (
                (participating & parent)[partner]
                | caretaker[partner]
                | (~presumed & (outside & parent)[partner])
                | (
                    unlinked_couple
                    & (participating & ~minor & ~has_grown_child)[partner]
                )
            )
        )
        # A minor parent cannot also be their own dependent.
        child = child & ~minor_parent
        children = linked_child_count(person, year, child)
        # An absent parent's id leaves room for the reported parent only
        # when the other slot is blank and neither id resolves at home.
        unlinked = child & unnamed
        remaining = max_(own_count - linked, 0)
        remaining = where(presumed, person.spm_unit.sum(unlinked), remaining)
        children = children + min_(remaining, person.spm_unit.sum(unlinked)).astype(int)

        # Count only a nonparticipating spouse with no income, never oneself.
        dependent = outside & (earned <= 0) & (unearned <= 0)
        spouse = married & dependent[partner] & ~grandparent_home
        # Section 3450.45.05 excludes common children and has no spouse
        # allowance. Section 3450.45.10.05 covers natural parents instead.
        common = child & (first >= 0) & (second >= 0) & (partner[first] == second)
        separate = children - linked_child_count(person, year, common)
        size = where(stepparent, 1 + separate, 1 + children + spouse)
        grant = p.amount_of_assistance

        def allocation(size):
            amount = grant.amount[min_(size, grant.max_table_size)]
            extra = max_(size - grant.max_table_size, 0)
            return amount + extra * grant.additional_member_amount

        allowance = allocation(size)
        # FSSA 3450.45.10.05: cover a working spouse's unmet needs,
        # including their separate children. A spouse without income
        # already increases the parent's allowance above.
        income = after_expense + unearned
        deficit = max_(allocation(1 + separate) - income, 0)
        supports_spouse = (
            outside & ~stepparent & married & outside[partner] & ~dependent[partner]
        )
        allowance = allowance + where(supports_spouse, deficit[partner], 0)
        paid = person("child_support_expense", year).astype(np.float64) + person(
            "alimony_expense", year
        ).astype(np.float64)
        # FSSA 3215.05.05: a legal parent cannot opt out. A named
        # stepparent can deduct outside support under 3450.45.05.
        named_step = (
            outside
            & nonrecipient(person, period)
            & can_receive
            & parent
            & married
            & (participating & parent)[partner]
        )
        deemed = max_(
            income
            - allowance
            - where(stepparent | named_step, paid / MONTHS_IN_YEAR, 0),
            0,
        )
        counts = (outside & parent) | presumed | stepparent
        return own + spm_unit.sum(where(counts, deemed, 0))
