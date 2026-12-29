from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    _is_able,
    entered_left_out_child,
    entered_stepparent,
    is_grandchild_by_entry,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


def spouse_index(person, period):
    """Row of each caretaker's spouse in the same SPM unit, or -1.

    Spouses share a return or a marital unit. Without roles, the model can take a
    parent and a grown child for a couple. An id that names one of the two as the
    other's parent rules that out.
    """
    year = period.this_year
    rows = np.arange(person.count)
    unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    is_caretaker = person("nd_tanf_is_caretaker", period)
    filer = is_caretaker & person("is_tax_unit_head_or_spouse", year)
    spouse = np.full(person.count, -1)
    for group, members in (
        (person.marital_unit, is_caretaker),
        (person.tax_unit, filer),
    ):
        pair = members & (group.sum(members) == 2)
        other = where(pair, group.sum(where(members, rows, 0)) - rows, -1).astype(int)
        related = (
            (first == other)
            | (second == other)
            | (first[other] == rows)
            | (second[other] == rows)
        )
        found = pair & (unit[other] == unit) & ~related
        spouse = where(found, other, spouse)
    return spouse


def second_parent_is_open(person, period, children):
    """Which of the children have a second parent whom neither an id nor an entry shows.

    A stepparent or a left-out child is entered only where the other children don't
    live with two able parents. So nobody at home is the second parent of a child who
    names one there. A grandchild whom a caretaker raises has no parent at home.
    """
    year = period.this_year
    both_ids = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    first, second = co_resident_parent_indices(person, year)
    place = entered_stepparent(person, period) | entered_left_out_child(person, period)
    shown = person.spm_unit.any(place) & ((first >= 0) | (second >= 0))
    grandchild = is_grandchild_by_entry(person, period)
    return children & ~both_ids & ~shown & ~grandchild


def may_be_unnamed_parent(person, period, children):
    """Whether the empty second id of one of the children can stand for each person.

    The ids rule out the parent whom the child names, and that parent's own parents
    and children.
    """
    year = period.this_year
    rows = np.arange(person.count)
    has_first = person("parent_1_id", year) != 0
    has_second = person("parent_2_id", year) != 0
    open_child = children & (has_first != has_second)
    first, second = co_resident_parent_indices(person, year)
    named = np.maximum(first, second)
    result = np.zeros(person.count, dtype=bool)
    if not np.any(open_child):
        return result
    for child in group_member_indices(person.spm_unit):
        parent = named[child]
        ruled_out = (parent >= 0) & (
            (parent == rows)
            | (first[parent] == rows)
            | (second[parent] == rows)
            | (first == parent)
            | (second == parent)
        )
        result |= (child >= 0) & (child != rows) & open_child[child] & ~ruled_out
    return result


def paid_premiums(person, period):
    """Health insurance premiums that each person pays."""
    # The direct input replaces the one without Medicare Part B, and that one includes
    # the other premiums. None of them holds pre-tax premiums.
    direct = person("health_insurance_premiums", period)
    without_part_b = person("health_insurance_premiums_without_medicare_part_b", period)
    other = person("other_health_insurance_premiums", period)
    pre_tax = person("pre_tax_health_insurance_premiums", period)
    reported = where(direct > 0, direct, max_(without_part_b, other))
    return max_(reported, 0) + max_(pre_tax, 0)


def is_stepparent_by_ids(person, period, parameters):
    """The stepparents, before nd_tanf_budgets_stepfamily looks at the whole unit."""
    year = period.this_year
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    parent = person("nd_tanf_is_known_parent", period)
    ssi = person("nd_tanf_receives_ssi", period)
    spouse = spouse_index(person, period)
    married_to_parent = (spouse >= 0) & parent[spouse]
    is_child = qualifies & ~is_caretaker
    needy = is_child & person("nd_tanf_meets_deprivation_requirement", period)
    included = needy & ~ssi
    eligible_child = where(person.spm_unit.any(included), included, needy)
    # Whose child a left-out child is, or one on SSI beside an eligible child, doesn't
    # matter here.
    left_out = entered_left_out_child(person, period)
    beside = left_out | (ssi & person.spm_unit.any(included))
    without_ids = is_child & ~beside & ~has_parent_ids(person, year)

    # A single id can leave out a second parent at home. That matters if one of the
    # two is incapacitated, because the parent is an eligible caretaker then. It also
    # matters if the home has more than wages: other income of this person, a payment
    # or a cost that comes off, or somebody whose needs only a stepparent's own standard
    # covers. So the ids then have to show that this person isn't the parent of any
    # eligible child. A child who names this person says nothing about the others.
    # A child on SSI beside an eligible one, and somebody on SSI, stay out either way.
    incapacitated = is_caretaker & ~_is_able(person, period, parameters)
    either_incapacitated = incapacitated | incapacitated[spouse]
    earns = person("tanf_gross_earned_income", period) > 0
    support_paid = add(person, period, ["child_support_expense", "alimony_expense"])
    pays = (support_paid > 0) | (paid_premiums(person, period) > 0)
    other_income = person("nd_tanf_gross_unearned_income", period) > 0
    open_child = second_parent_is_open(person, period, eligible_child)
    ids_are_complete = ~person.spm_unit.any(open_child) | (
        (linked_child_count(person, year) > 0)
        & ~may_be_unnamed_parent(person, period, open_child)
    )
    parent_pays = support_paid[spouse] > 0
    child_care = person.spm_unit("nd_tanf_work_child_care_expenses", period) > 0
    own_needs = person.spm_unit.any(~is_caretaker & (ssi | ~qualifies))
    matters = (
        either_incapacitated
        | other_income
        | (earns & (pays | own_needs))
        | parent_pays
        | child_care
    )
    known = ids_are_complete | ssi | ~matters

    # The grant stays as it was where no entry settles the rule for stepparents:
    # the parent gets SSI (the manual and the code differ), the family already got
    # aid (a stepparent's income doesn't count for six months after a marriage), or
    # support is entered for the parent and every eligible child gets SSI.
    enrolled = person.spm_unit("is_tanf_enrolled", period)
    support = max_(person("nd_tanf_child_support_received", period), 0) - max_(
        person("nd_tanf_excluded_child_support", period), 0
    )
    all_on_ssi = ~person.spm_unit.any(included)
    unsettled = enrolled | ssi[spouse] | (all_on_ssi & (support[spouse] > 0))
    return (
        is_caretaker
        & ~parent
        & married_to_parent
        & ~person.spm_unit.any(without_ids)
        & known
        & ~unsettled
    )


class nd_tanf_is_stepparent(Variable):
    value_type = bool
    entity = Person
    label = "Stepparent whom North Dakota TANF doesn't pay for"
    documentation = (
        "The spouse of a parent, without an eligible child of their own at home. "
        "Parent ids show this, or this entry. If an eligible child has no id, only an "
        "entry shows a stepparent. Enter it for each month it applies. An "
        "April entry overrides an id only in April. A true entry overrides an id "
        "naming that spouse alongside a parent at home, unless the child is "
        "entered as left out or another eligible child at home names the same parent "
        "without naming that spouse. The ids also stand if another eligible child has "
        "no parent ids and isn't entered as left out. With parent ids for all children, "
        "enter both counts of own children including grown children but excluding "
        "stepchildren (own_children_in_household). When the counts agree with the "
        "parent's links and the stepparent's positive count is lower, it tells how "
        "many of the youngest naming both are children of both, skipping children "
        "receiving support. Counts alone cannot say whether an older child "
        "is shared and the younger names a stepparent. Enter both actual "
        "parent IDs for each child, including after a property sale. A "
        "spouse whom only a left-out child of both names is one "
        "(nd_tanf_is_left_out_child). If a child's ids name only one of "
        "two parents at home, the other one counts as a stepparent, so enter both. "
        "In some homes a child with only one id doesn't make the other one a "
        "stepparent: one of the two is incapacitated, disabled, on SSI or 65 or older, "
        "the parent pays support, the family has costs of child care, the other one "
        "has income other than wages, or the other one earns wages and pays support or "
        "health insurance premiums or lives with a child on SSI or a grown dependent. "
        "Then enter "
        "the second id too: an id that names nobody at home shows a parent who lives "
        "elsewhere. "
        "Nobody counts as a stepparent either if the parent gets SSI, if the family "
        "already gets TANF (is_tanf_enrolled), or if every eligible child gets SSI "
        "and support is entered for the parent. To apply the rule for stepparents to "
        "such a family, enter this variable, and nd_tanf_is_left_out_child for a "
        "child of both spouses. See nd_tanf_budgets_stepfamily for the whole home. "
        "The grant leaves out a stepparent's needs and counts part of their income "
        "(nd_tanf_stepparent_income). An entry for one person sets everybody without "
        "an entry to false, so enter it for each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        # "No stepparent may be included as a second eligible caretaker"
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        # N.D.A.C. 75-02-01.2-01(12), PDF pages 4-5
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=4",
    )

    def formula(person, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            # The ages of the deprivation test have no value before then.
            return person.filled_array(False)
        return is_stepparent_by_ids(person, period, parameters) & person.spm_unit(
            "nd_tanf_budgets_stepfamily", period
        )
