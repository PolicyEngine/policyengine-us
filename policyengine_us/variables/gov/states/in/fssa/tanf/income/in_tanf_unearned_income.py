from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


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


def _marital_units_entered(simulation):
    """Whether the marital units come from the caller, not from a guess.

    Both attributes hold the situation as it was entered. Datasets have none,
    and their marital units always stand.
    """
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    return not situation or situation.get("marital_units") is not None


def _partner_rows(person, year, age, shared_return, related, claimed):
    """The row of each person's spouse in the unit, or -1.

    Entered marital units stand. Without them the model pairs the two oldest
    adults of a tax unit by age. If the tax units are missing too, several homes
    share one, and it finds no pair in most of them. So a home without a pair
    gets its own here, by the same ages. Ages make no couple of relatives or of
    somebody entered as a dependent.
    """
    row = np.arange(person.count)
    unit = person.spm_unit.members_entity_id
    marital = person.marital_unit
    together = (marital.nb_persons() == 2) & (marital.min(unit) == marital.max(unit))
    guessed = marital("is_couple_inferred_from_ages", year)
    close = marital.max(age) - marital.min(age) < PARTNER_AGE_GAP
    other = where(together, marital.sum(row) - row, -1).astype(int)
    likely = close & ~related(other) & ~claimed & ~claimed[other]
    partner = where(~guessed | likely, other, -1)
    if _marital_units_entered(person.simulation):
        return partner

    open_home = shared_return & ~person.spm_unit.any(marital.nb_persons() == 2)
    if not open_home.any():
        return partner
    apart = person("is_separated", year)
    student = person("is_full_time_student", year)
    first_age = person.spm_unit.max(where(age >= 18, age, -1))
    first = person.spm_unit.max(where(age == first_age, row, -1)).astype(int)
    # A pupil under 24 or anyone under 19 can be the older adult's child.
    grown = (age >= 24) | ((age >= 19) & ~student)
    others = grown & (row != first)
    second_age = person.spm_unit.max(where(others, age, -1))
    oldest_other = where(others & (age == second_age), row, -1)
    second = person.spm_unit.max(oldest_other).astype(int)
    pair = (
        open_home
        & (first_age >= 18)
        & (second >= 0)
        & (first_age - second_age < PARTNER_AGE_GAP)
        & ~apart[first]
        & ~apart[second]
        & ~related(second)[first]
        & ~claimed[first]
        & ~claimed[second]
    )
    partner = where(pair & (row == first), second, partner)
    return where(pair & (row == second), first, partner).astype(int)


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
        own = spm_unit.sum(where(participating, unearned, 0))

        # SSI recipients neither contribute income nor increase an allowance.
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        outside = ~participating & ~on_ssi
        if not outside.any():
            return own

        gov = parameters(period).gov
        p = gov.states["in"].fssa.tanf
        earned = person("tanf_gross_earned_income", period)
        after_expense = max_(earned - p.income.deductions.work_expense.amount, 0)
        minor = (
            person("age", year) < gov.hhs.tanf.cash.eligibility.age_limit.non_student
        )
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
        possible_grown = np.zeros(person.count, dtype=int)
        for member in group_member_indices(person.spm_unit):
            possible_grown += (
                (member >= 0) & ~minor[member] & (age >= age[member] + PARENT_AGE_GAP)
            )
        own_count = person("own_children_in_household", year)
        parent |= (
            ~minor
            & (open_count > 0)
            & (own_count - linked >= open_count)
            & (own_count - linked > possible_grown)
        )
        parent |= possible_parent(person, year) & person.spm_unit.any(
            in_unit & ~has_parent_ids(person, year)
        )
        without_ids = ~has_parent_ids(person, year)
        # One id that finds nobody at home doesn't name the parent who lives here.
        unnamed = free_slot & (first < 0) & (second < 0)
        # A blank slot can hide an unmarried parent. Compare each candidate
        # with the named parent, the sole reported parent, or the head of
        # this child's return. These age comparisons are imputations.
        row = np.arange(person.count)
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
        reported = person.spm_unit.max(where(parent, row, -1)).astype(int)
        one_parent = person.spm_unit.sum(parent) == 1
        anchor = where(first >= 0, first, second)
        anchor = where(without_ids & one_parent, reported, anchor)
        no_parent = unnamed & ~person.spm_unit.any(parent)
        anchor = where(no_parent, head, anchor)
        # A role worked out from ages can change with another home's entries, so
        # only an entry shows that an adult is a dependent.
        role = person("tax_unit_role_input", year)
        claimed = role == role.possible_values.DEPENDENT
        if has_input_for_period(person.simulation, "is_tax_unit_dependent", year):
            claimed = claimed | person("is_tax_unit_dependent", year)

        def relatives(other):
            return _siblings(other, id1, id2) | _parent_and_child(other, first, second)

        partner = _partner_rows(person, year, age, shared_return, relatives, claimed)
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
        presumed = (
            (presumed | middle)
            & outside
            & ~parent
            & (linked == 0)
            & ~person("claimed_as_dependent_on_another_return", year)
        )
        grandparent_home &= presumed
        # FSSA 3450.45.05: a spouse of a participating parent. In the
        # absence of links use the participating spouse of a presumed parent.
        unlinked_couple = (
            presumed & ~grandparent_home & person.spm_unit.any(in_unit & no_parent)
        )
        married = partner >= 0
        stepparent = (
            outside
            & ~minor
            & ~parent
            & married
            & (
                (participating & parent)[partner]
                | (unlinked_couple & (participating & ~minor)[partner])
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
        allowance = grant.amount[min_(size, grant.max_table_size)]
        extra = max_(size - grant.max_table_size, 0)
        allowance = allowance + extra * grant.additional_member_amount
        paid = person("child_support_expense", year).astype(np.float64) + person(
            "alimony_expense", year
        ).astype(np.float64)
        deemed = max_(
            after_expense
            + unearned
            - allowance
            - where(stepparent, paid / MONTHS_IN_YEAR, 0),
            0,
        )
        counts = (outside & parent) | presumed | stepparent
        return own + spm_unit.sum(where(counts, deemed, 0))
