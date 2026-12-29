from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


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
        parent |= possible_parent(person, year) & person.spm_unit.any(
            in_unit & ~has_parent_ids(person, year)
        )
        without_ids = ~has_parent_ids(person, year)
        # If nothing shows whose the children are, the adults who are nobody's
        # tax dependents count as their parents. An imputation, not a rule.
        presumed = (
            outside
            & ~minor
            & ~person("is_tax_unit_dependent", year)
            & person.spm_unit.any(minor & without_ids)
            & ~person.spm_unit.any(parent)
        )
        # FSSA 3450.45.05: a stepparent, the spouse of a participating parent.
        stepparent = (
            outside & ~minor & ~parent & person.marital_unit.any(parent & participating)
        )
        children = linked_child_count(person, year, child)
        # An absent parent's id leaves room for the reported parent only
        # when the other slot is blank and neither id resolves at home.
        free_slot = (person("parent_1_id", year) == 0) | (
            person("parent_2_id", year) == 0
        )
        unlinked = child & free_slot & (first < 0) & (second < 0)
        remaining = max_(person("own_children_in_household", year) - linked, 0)
        remaining = where(presumed, person.spm_unit.sum(child & without_ids), remaining)
        children = children + min_(remaining, person.spm_unit.sum(unlinked)).astype(int)

        # Count only a nonparticipating spouse with no income, never oneself.
        dependent = outside & (earned <= 0) & (unearned <= 0)
        spouse = person.marital_unit.sum(dependent) > dependent
        # Section 3450.45.05 excludes common children and has no spouse
        # allowance. Section 3450.45.10.05 covers natural parents instead.
        marriage = person.marital_unit.reference_entity.members_entity_id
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
