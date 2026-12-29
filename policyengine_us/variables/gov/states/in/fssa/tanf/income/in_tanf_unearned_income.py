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
        marriage = person.marital_unit.reference_entity.members_entity_id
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
            siblings = ((id1 != 0) & ((id1 == id1[other]) | (id1 == id2[other]))) | (
                (id2 != 0) & ((id2 == id1[other]) | (id2 == id2[other]))
            )
            related = (
                siblings
                | (first == other)
                | (second == other)
                | (first[other] == row)
                | (second[other] == row)
            )
            plausible = (
                (marriage == marriage[other])
                | (
                    (age >= age[member] + PARENT_AGE_GAP)
                    & (np.abs(age - age[other]) < 16)
                )
            ) & ~related
            presumed |= (
                (member >= 0)
                & open_child[member]
                & (
                    (no_parent[member] & (row == other))
                    | (
                        plausible
                        & (
                            without_ids[member]
                            | ~no_parent[member]
                            | (marriage == marriage[other])
                        )
                    )
                )
            )
            # The head or oldest person can be the grandparent. A younger adult
            # then is the parent, or a spouse much younger than the head. Neither
            # tax nor marital units settle this, as they can be worked out from
            # ages, and in another way beside another home.
            grandparent = age[other] - age[member] >= GRANDPARENT_AGE_GAP
            between = (
                (member >= 0)
                & open_child[member]
                & no_parent[member]
                & (age[other] - age >= 16)
                & (
                    age - age[member]
                    >= where(grandparent, PARENT_AGE_GAP, SIBLING_AGE_GAP)
                )
                & ~siblings
            )
            middle |= between
            grandparent_home |= between & grandparent
        middle &= ~minor
        presumed &= (~minor | minor_parent) & (
            minor_parent
            | missing_head
            | shared_return
            | ~person("is_tax_unit_dependent", year)
        )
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
        stepparent = (
            outside
            & ~minor
            & ~parent
            & (
                person.marital_unit.any(participating & parent)
                | (unlinked_couple & person.marital_unit.any(participating & ~minor))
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
        spouse = (person.marital_unit.sum(dependent) > dependent) & ~grandparent_home
        # Section 3450.45.05 excludes common children and has no spouse
        # allowance. Section 3450.45.10.05 covers natural parents instead.
        common = (
            child & (first >= 0) & (second >= 0) & (marriage[first] == marriage[second])
        )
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
