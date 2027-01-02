from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


class me_tanf_support_ties_known(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maine TANF support responsibilities are known for the year"
    definition_period = YEAR
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        """Use one support rule for the unit across all twelve months."""
        person = spm_unit.members
        member = np.zeros(person.count, dtype=bool)
        supported = np.zeros(person.count, dtype=bool)
        dependent = np.zeros(person.count, dtype=bool)
        adult = np.zeros(person.count, dtype=bool)
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        for month in period.get_subperiods(MONTH):
            adult |= person("age_in_month", month) >= limit.non_student
            dependent |= dependent_children(person, month, limit)
            included = person("me_tanf_is_assistance_unit_member", month)
            member |= included
            # Rule 120A IV B(4)(a). Match the allocation's SSI and
            # immigration exclusions, not a child who has aged out.
            supported |= (
                ~included
                & ~person("me_tanf_excluded_from_assistance_group", month)
                & (
                    ~person("me_tanf_immigration_eligible_person", month)
                    | person("receives_ssi", month)
                    | (person("ssi", month) > 0)
                )
            )
        rows, _, uncertain = support_rows(
            spm_unit, period, adult, member, supported, dependent, check=True
        )
        # Each distinct set needs a separate chart. No adult may fund two.
        groups = np.unique(rows, axis=0)
        uses = np.bincount(groups[groups >= 0], minlength=person.count)
        return ~spm_unit.any(uncertain | (uses > 1))


def dependent_children(person, month, limit):
    """Maine's dependent children, without an adult pupil who has a child here."""
    dependent = person("me_tanf_is_dependent_child", month)
    adult = person("age_in_month", month) >= limit.non_student
    parent = is_parent_of_child_in_spm_unit(person, month.this_year, dependent)
    return dependent & ~(adult & parent)


def support_rows(spm_unit, year, adult, member, supported, dependent, check=False):
    """Return sorted supporter indices for each person and flag unresolved ties.

    `adult` says who is one in the month, or in any month of the year.
    """
    person = spm_unit.members
    units = spm_unit.members_entity_id
    rows, valid, older, named, complete, grandparent = home_ties(person, year)
    able = member & adult
    eligible = valid & able[rows] & (units[rows] == units[:, None]) & supported[:, None]
    couples = person.marital_unit.reference_entity.members_entity_id
    pair = person.marital_unit.nb_persons() == 2
    filer = person("is_tax_unit_head_or_spouse", year)
    first, second = co_resident_parent_indices(person, year)
    index = np.arange(person.count)[:, None]
    parent_and_child = (
        (rows == first[:, None])
        | (rows == second[:, None])
        | (first[rows] == index)
        | (second[rows] == index)
    )
    # A marital unit holds a married couple. Tax roles can pair adults who
    # aren't married, and a couple can file two returns.
    married = (
        pair[:, None]
        & (couples[rows] == couples[:, None])
        & filer[:, None]
        & filer[rows]
        & ~parent_and_child
    )
    partners = eligible & married
    spouse = partners.any(axis=1)
    child = supported & ~spouse & dependent

    possible = older & (named | ~complete[:, None])
    # A child whose ID names somebody is in their count at any age.
    candidates = np.bincount(rows[possible | named], minlength=person.count)
    count = person("own_children_in_household", year)
    full = (count > 0) & (count >= candidates) & ~grandparent
    parents = (named | (possible & full[rows])) & adult[rows]
    supporters = partners | (eligible & child[:, None] & parents)
    result = np.where(supporters, rows, -1)
    result.sort(axis=1)
    if not check:
        return result, spouse, None

    exhausted = (count > 0) & (linked_child_count(person, year) >= count)
    ruled_out = (
        complete[:, None]
        | (grandparent | exhausted | reported_nonparent(person, year))[rows]
    )
    for parent in (first, second):
        ruled_out |= (parent >= 0)[:, None] & (
            (rows == first[parent, None]) | (rows == second[parent, None])
        )
    # A spouse of a parent may be a stepparent even with two other IDs.
    step = np.zeros_like(valid)
    for parent, identified in zip(rows.T, parents.T):
        step |= identified[:, None] & married[parent]
    unresolved = eligible & ~parents & (~ruled_out | step)
    uncertain = child & (unresolved.any(axis=1) | (parents.sum(axis=1) > 2))
    return result, spouse, uncertain


def home_ties(person, year):
    """Who else is at home, who is old enough to be a parent, and who is named as one.

    Also says who raises a grandchild. A child who names two other parents explains
    that entry, so it says nothing about the other children at home.
    """
    age = person("age", year)
    rows = np.stack(list(household_member_indices(person)), axis=1)
    valid = (rows >= 0) & (rows != np.arange(person.count)[:, None])
    older = valid & (age[rows] >= age[:, None] + PARENT_AGE_GAP)
    first, second = co_resident_parent_indices(person, year)
    named = valid & ((rows == first[:, None]) | (rows == second[:, None]))
    complete = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    of_others = older & (complete & person("is_child", year))[:, None] & ~named
    explained = np.bincount(rows[of_others], minlength=person.count) > 0
    grandparent = person("is_grandparent_raising_grandchild", year) & ~explained
    return rows, valid, older, named, complete, grandparent


def may_live_with_parent(person, year, adult):
    """Whether the entries leave open that an adult at home is a parent.

    They rule out somebody who reports no own child, whose own children are all
    named by parent IDs, or who raises a grandchild.
    """
    rows, _, older, _, _, grandparent = home_ties(person, year)
    count = person("own_children_in_household", year)
    ruled_out = (
        reported_nonparent(person, year)
        | ((count > 0) & (linked_child_count(person, year) >= count))
        | grandparent
    )
    open_parent = adult & ~ruled_out
    return (older & open_parent[rows]).any(axis=1)


def reported_nonparent(person, year):
    """A missing row and a website zero for everyone supply no evidence."""
    flags = entered_values(person, "is_parent", year)
    counts = entered_values(person, "own_children_in_household", year)
    if flags is None or counts is None:
        return np.zeros(person.count, dtype=bool)
    negative = np.array([flag is not None and not flag for flag in flags])
    zero = np.array([count == 0 for count in counts])
    positive = np.array([bool(flag) for flag in flags])
    return (person("own_children_in_household", year) == 0) & (
        negative | (zero & ~positive & person.household.any(~zero))
    )
