"""Tax filers in a Texas TANF home who aren't a parent of the children there.

A-221 of the Texas Works Handbook puts each legal parent in the certified group.
It includes a brother or sister only as a child under the age limit, and nobody
else as a caretaker if a legal parent is at home and able to provide care.
1 TAC 372.403 then leaves the others' income out.
"""

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported as has_answer
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
)

# Assumptions for homes without parent IDs, not rules of the program. Two adults
# at least CO_PARENT_AGE_GAP years apart aren't taken for a child's two parents,
# nor is somebody less than that older than the child beside an older filer. At
# GRANDPARENT_AGE_GAP the older adult is taken for a grandparent.
CO_PARENT_AGE_GAP = 16
GRANDPARENT_AGE_GAP = 20


def other_adults(person, period, parameters):
    """Return who is outside the certified group and whose place is open.

    Both look at the children on other returns in the SPM unit. A child whom a
    grandparent claims is on the return of the parent whom the IDs name, if that
    parent files. Somebody is outside if their return holds no child and every
    child is shown not to be theirs. The place is open if that can't be told, but
    they are unlikely to be a parent of these children. Everybody else counts as a
    parent.
    """
    year = period.this_year
    p = parameters(period).gov.states.tx.tanf
    age = person("age", year)
    student = person("is_full_time_student", year)
    grown = person("age_in_month", period) >= where(
        student, p.age_threshold.student_dependent, p.age_threshold.minor_child
    )
    child = person("tx_tanf_age_eligible_child", period)
    filer = person("is_tax_unit_head_or_spouse", year)
    own_children = person("own_children_in_household", year)
    # A blank on another return also stores zero. Only an explicit zero
    # rules out parenthood, and a named parent still takes precedence.
    count_entered = has_answer(person, "own_children_in_household", year)
    parent_entered = has_answer(person, "is_parent", year)
    reported_parent = parent_entered & person("is_parent", year)
    blank = ~count_entered & ~parent_entered
    no_children = ((own_children == 0) & count_entered) | (
        ~count_entered & parent_entered & ~person("is_parent", year)
    )
    person_id = person("person_id", year)
    first_id = person("parent_1_id", year)
    second_id = person("parent_2_id", year)
    row = np.arange(person.count)
    tax_unit = person.tax_unit
    returns = tax_unit.reference_entity.members_entity_id
    units = person.spm_unit.reference_entity.members_entity_id

    def shares_parent(other):
        # The shared parent can be in either slot and need not live here.
        shared = np.zeros(person.count, dtype=bool)
        for parent_id in (first_id, second_id):
            named = (parent_id == first_id[other]) | (parent_id == second_id[other])
            shared |= (parent_id != 0) & named
        return shared

    # Each child's parents at home: those the IDs name, or else the filers who
    # claim the child.
    oldest = tax_unit.max(where(filer, age, -np.inf))
    youngest = tax_unit.min(where(filer, age, np.inf))
    reported = tax_unit.max(where(filer, own_children, 0))
    couple_claims = tax_unit.sum(filer) > 1
    parents = [
        where((index >= 0) & (units[index] == units), index, -1)
        for index in co_resident_parent_indices(person, year)
    ]
    for index, other in (parents, parents[::-1]):
        both = where(other >= 0, other, index)
        named = index >= 0
        oldest = where(named, max_(age[index], age[both]), oldest)
        youngest = where(named, min_(age[index], age[both]), youngest)
        reported = where(named, max_(own_children[index], own_children[both]), reported)

    # A child who names a filer on another return and nobody on this one.
    named_here = np.zeros(person.count, dtype=bool)
    named_there = np.zeros(person.count, dtype=bool)
    for index in parents:
        same = returns[index] == returns
        named_here |= (index >= 0) & same
        named_there |= (index >= 0) & ~same & filer[index]
    parent_files_apart = named_there & ~named_here
    names_parent = (parents[0] >= 0) | (parents[1] >= 0)

    # A grandparent can count a grown child, but not one whose two parent
    # slots already name other people. Counts cover the whole household.
    possible_grown_children = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.household):
        first, second = first_id[member], second_id[member]
        available = (
            (first == 0)
            | (second == 0)
            | (first == second)
            | (first == person_id)
            | (second == person_id)
        )
        possible_grown_children += (
            (member >= 0)
            & grown[member]
            & (age - age[member] >= PARENT_AGE_GAP)
            & available
        )

    individual_partner = person("is_unmarried_partner_of_household_head", year)
    partner = person.spm_unit.any(individual_partner)
    claims_child = np.zeros(person.count, dtype=bool)
    is_named = np.zeros(person.count, dtype=bool)
    open_child = np.zeros(person.count, dtype=bool)
    unlikely = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        here = (member >= 0) & child[member]
        own = here & (returns[member] == returns) & ~parent_files_apart[member]
        claims_child |= own
        elsewhere = here & ~own
        names = (person_id != 0) & (
            (first_id[member] == person_id) | (second_id[member] == person_id)
        )
        two_others = (
            (person_id != 0)
            & (first_id[member] != 0)
            & (second_id[member] != 0)
            & (first_id[member] != second_id[member])
        )
        # A brother or sister of the child, or a parent, brother or sister of
        # the child's parent. Their spouse on a joint return isn't a parent either.
        relative = shares_parent(member)
        for index in parents:
            parent = where(member >= 0, index[member], -1)
            relative |= (
                (parent >= 0)
                & (parent != row)
                & (
                    shares_parent(parent)
                    | (parents[0][parent] == row)
                    | (parents[1][parent] == row)
                )
            )
        relative = tax_unit.any(filer & relative & ~names)
        years_older = age - age[member]
        older_filer = youngest[member] - age[member] >= CO_PARENT_AGE_GAP
        young = (years_older < CO_PARENT_AGE_GAP) & older_filer
        too_young = (years_older < PARENT_AGE_GAP) | (
            young
            & (youngest[member] - age >= CO_PARENT_AGE_GAP)
            & (own_children <= 0)
            & ~reported_parent
            & ~individual_partner
        )
        grandparent = (
            (age - oldest[member] >= GRANDPARENT_AGE_GAP)
            & older_filer
            & ~partner
            & (own_children <= possible_grown_children)
        )
        shown = two_others | relative | too_young | grandparent | no_children
        age_gap = (age - oldest[member] >= CO_PARENT_AGE_GAP) | (
            youngest[member] - age >= CO_PARENT_AGE_GAP
        )
        apart = age_gap & ~partner
        # For peers of the claiming parent, a blank cannot distinguish
        # a second parent from an unrelated partner. Keep the existing
        # age rules for young filers and adults a generation apart.
        unknown = blank & older_filer & ~age_gap
        reports_none = (own_children <= 0) & (reported[member] > 0)
        is_named |= elsewhere & names
        open_child |= elsewhere & ~names & ~shown
        unlikely |= (
            elsewhere
            & ~names
            & (
                shown
                | unknown
                | young
                | apart
                | reports_none
                | names_parent[member]
                | couple_claims[member]
            )
        )

    caretaker = filer & (claims_child | is_named)
    # 1 TAC 372.403(4) counts the income of a parent's spouse, also with a
    # return of their own.
    couple = person.marital_unit
    married = (
        (couple.nb_persons() == 2)
        & ~couple("is_couple_inferred_from_ages", year)
        & (couple.max(returns) != couple.min(returns))
        & couple.any(caretaker)
    )
    candidate = filer & ~is_named & ~married & person.spm_unit.any(caretaker)
    # A-1424 takes the needs of a relative whom the parents can claim off their
    # income. The model doesn't do that, so the place of such a relative stays open.
    # Without income beyond the work expense, the family may support them.
    claimable = person("claimable_as_dependent_on_another_return", year) | person(
        "claimed_as_dependent_on_another_return", year
    )
    expense = p.income.deductions.work_expense * MONTHS_IN_YEAR
    has_income = tax_unit.any(
        (add(person, year, ["tx_tanf_gross_earned_income"]) > expense)
        | (add(person, year, ["tx_tanf_gross_unearned_income"]) > 0)
    )
    # Another relative can be the caretaker if the parent isn't able to care for the
    # child, which SSI leaves open. 1 TAC 372.403(5) counts the income of the
    # parents of a minor parent.
    on_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    open_caretaker = person.spm_unit.any(caretaker & (on_ssi | ~grown))
    one_unit = tax_unit.max(units) == tax_unit.min(units)
    leaves = (
        candidate
        & grown
        & one_unit
        & ~claims_child
        & ~open_child
        & ~claimable
        & has_income
        & ~open_caretaker
    )
    whole_return = tax_unit.any(leaves) & ~tax_unit.any(filer & ~leaves)
    outside = whole_return & ~is_named & ~child
    included = person("tx_tanf_categorically_eligible_person", period)
    return outside, candidate & included & unlikely & ~outside
