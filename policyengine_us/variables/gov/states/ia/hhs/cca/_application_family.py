"""Find the family on the adults' Iowa child care application.

IAC 441-170.2(1)"e" counts spouses, parents and their children who live in the
same household. The parents are those of the children who receive the care (IAC
441-170.1). Another adult in the home isn't in the family: "Do not consider
companion in the home in determining family size or income unless there is a
common child" (Employees' Manual 13-G, page 56).
"""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    child_count,
    has_unlinked_child,
    is_child_of,
    is_child_on_minors_application,
    is_minor,
    needs_aid,
    parent_rows,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    household_has_parent_ids,
)


def connect(count, pairs):
    """Number the groups that pairs of rows form. A row of -1 names no one."""
    one, other = np.concatenate([np.stack(pair) for pair in pairs], axis=1)
    named = (one >= 0) & (other >= 0)
    one, other = one[named], other[named]
    group = np.arange(count)
    while True:
        lowest = np.minimum(group[one], group[other])
        joined = group.copy()
        np.minimum.at(joined, one, lowest)
        np.minimum.at(joined, other, lowest)
        if np.array_equal(joined, group):
            return group
        group = joined


def family_of(person, period, parameters, children):
    """Sort each SPM unit by the entries about its people.

    Return who applies for the selected children, who is outside their family,
    and whether the entries settle both. If they don't, no one is outside.
    """
    year = period.this_year
    unit = person.spm_unit
    rows = np.arange(person.count)
    # A special needs child counts as a child until age 19.
    adult = person("is_adult", year) & ~person("ia_cca_eligible_child", period)
    has_ids = has_parent_ids(person, year)
    reports_child = has_unlinked_child(person, period)
    first, second = parent_rows(person, year)
    spouse = _ssi_spouse_index(person, year)
    files = person("is_tax_unit_head_or_spouse", year)
    is_head = person("is_tax_unit_head", year)
    head = person.tax_unit.max(np.where(is_head, rows, -1)).astype(int)

    # Parent ids name the parents. For a child without ids, the head of the
    # tax unit stands in. Spouses and parents of a common child apply together.
    group = connect(
        person.count,
        [
            (first, second),
            (rows, spouse),
            (np.where(files, rows, -1), head),
            (np.where(children, rows, -1), first),
            (np.where(children & ~has_ids, rows, -1), head),
        ],
    )
    lowest = unit.min(np.where(children, group, person.count))
    is_one_group = lowest == unit.max(np.where(children, group, -1))
    applies = is_one_group & (group == lowest) & ~children

    # The applicants' children are in the family, and so are their children's
    # spouses and children. A tax unit's members without ids go with its head.
    # The applicants' own parents aren't in it.
    is_grandparent = ~applies & (child_count(person, year, applies) > 0)
    family = applies | (is_one_group & children)
    while True:
        joined = family | (
            ~is_grandparent
            & (
                is_child_of(person, year, family)
                | (~has_ids & (head >= 0) & family[head])
                | ((spouse >= 0) & family[spouse])
            )
        )
        if np.array_equal(joined, family):
            break
        family = joined

    # Another adult is outside if no entry ties them to the family. A minor
    # parent's partner is in that minor's family.
    rest = is_one_group & ~family
    minors_child = is_child_of(person, year, is_minor(person, period, parameters))
    has_child_here = child_count(person, year, family & ~minors_child) > 0
    is_tied = person.tax_unit.any(family) | has_child_here
    is_apart = adult & ~reports_child & (is_grandparent | ~is_tied)
    # A child of someone outside is outside. Any other child who lives here and
    # needs no aid counts in the family (Employees' Manual 13-G, page 55).
    outside = rest & is_apart
    outside = outside | (rest & ~adult & is_child_of(person, year, outside))
    # A child without ids, in a home where others have them, may be the child of a
    # teenager or a grown child of the applicants.
    age_limit = parameters(period).gov.states.ia.hhs.cca.eligibility.child_age_limit
    may_be_parent = (
        family
        & ~applies
        & (person("age", year) >= age_limit)
        & (child_count(person, year) == 0)
    )
    is_left_out = children & ~has_ids & household_has_parent_ids(person, year)
    # An adult who only shares the applicants' tax unit may be their child or not.
    is_linked = is_child_of(person, year, family)
    is_linked = is_linked | ((spouse >= 0) & is_linked[spouse])
    is_partner = child_count(person, year, minors_child) > 0
    # Without ids for each minor, another adult may be a parent here whom nobody
    # entered as one. So may a minor who heads a tax unit and has no
    # parent here.
    names_no_parent = ~adult & (first < 0)
    is_open = (
        (rest & adult & (~is_apart | unit.any(names_no_parent)))
        | (rest & ~adult & ~outside & ((first >= 0) | files))
        | (family & adult & ~applies & ~is_linked & ~is_partner)
        | (family & ~applies & reports_child & unit.any(children & ~has_ids))
        | (is_left_out & unit.any(may_be_parent))
        | (children & (child_count(person, year, children) > 0))
    )
    is_settled = is_one_group & unit.any(applies) & ~unit.any(is_open)
    return applies & is_settled, outside & is_settled, is_settled


def adults_application(person, period, parameters):
    """Return family_of for the children on the adults' application.

    Nothing is settled if a minor may be a parent and the entries don't show
    who applies (ia_cca_minor_parent_is_known).
    """
    year = period.this_year
    may_be_parent = (
        ~person("is_adult", year)
        & ~person("is_tax_unit_head_or_spouse", year)
        & ((child_count(person, year) > 0) | has_unlinked_child(person, period))
    )
    is_known = person.spm_unit("ia_cca_minor_parent_is_known", period)
    children = (
        needs_aid(person, period)
        & ~is_child_on_minors_application(person, period)
        & (is_known | ~person.spm_unit.any(may_be_parent))
    )
    return family_of(person, period, parameters, children)
