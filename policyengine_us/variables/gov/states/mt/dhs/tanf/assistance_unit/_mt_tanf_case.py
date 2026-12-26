"""Who the entries place in a Montana TANF case.

Manual 201-1 and ARM 37.78.208: the case holds the minor children, their
parents and a parent's spouse. A grandparent, a grown child or another adult
in the home stays out, and so does their income. Tax roles alone can't tell
such an adult from a parent. The parent ids and own_children_in_household can.
"""

from policyengine_us.model_api import *
from policyengine_core.periods import instant
from policyengine_us.variables.gov.states.mt.dhs.tanf.income.mt_tanf_countable_income import (
    _combined_income_before_child_support,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def is_tanf_parent(person, period):
    year = period.this_year
    # A minor parent can lack a tax head role, and a dependent student
    # filing separately can have one. Use the same roles for work and payment.
    filer = person("is_tax_unit_head_or_spouse", year)
    minor_parent = person("is_child", year) & person("is_parent", year)
    return (filer | minor_parent) & ~person("mt_tanf_eligible_child", period)


def _child_with_unnamed_parent(person, period):
    year = period.this_year
    unnamed = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    return person("mt_tanf_eligible_child", period) & unnamed


def shown_parent(person, period):
    """Adults whom the entries show to be a child's parent or the parent's spouse."""
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    named = linked_child_count(person, year, child) > 0
    # The count of own children includes grown ones. It shows the parent of a
    # minor only when no adult in the home is at least 12 years younger.
    age = person("age", year)
    youngest_adult = person.household.min(where(child, np.inf, age))
    own_children = person("own_children_in_household", year)
    own_minor = (
        (own_children > linked_child_count(person, year))
        & (age - youngest_adult < 12)
        & person.spm_unit.any(_child_with_unnamed_parent(person, period))
    )
    parent = ~child & (named | own_minor)
    filer = is_tanf_parent(person, period)
    spouse = person.tax_unit.any(filer & parent) | person.marital_unit.any(parent)
    return parent | (filer & spouse)


def outside_case(person, period):
    """Adults whom the parent ids place elsewhere in the family or outside it."""
    # The edition of manual 201-1 used here took effect on July 1, 2021.
    if period.start < instant("2021-07-01"):
        return person.filled_array(False)
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    filer = is_tanf_parent(person, period)
    first, second = co_resident_parent_indices(person, year)
    linked = linked_child_count(person, year)
    both_named = ~person.spm_unit.any(_child_with_unnamed_parent(person, period))
    placed = (first >= 0) | (second >= 0) | (linked > 0) | both_named
    # A filer who claims a child stands in for a parent, unless the child's
    # ids name another filer in the home.
    names_filer = ((first >= 0) & filer[first]) | ((second >= 0) & filer[second])
    claims_child = filer & person.tax_unit.any(child & ~names_filer)
    return (
        person("is_adult", year)
        & ~child
        & person.spm_unit.any(child)
        & placed
        & (person("own_children_in_household", year) <= linked)
        & ~shown_parent(person, period)
        & ~claims_child
        # A pregnant woman can have a case of her own.
        & ~person("mt_tanf_demographic_eligible_person", period)
    )


def least_grant(spm_unit, period, parameters):
    """Lowest grant of the cases that the entries allow, infinite if there is one case."""
    person = spm_unit.members
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    paid = person("mt_tanf_payment_eligible_requirements", period)
    filer = is_tanf_parent(person, period)
    shown = shown_parent(person, period)
    unknown = ~child & ~shown & ~outside_case(person, period)
    size = spm_unit("mt_tanf_assistance_unit_size", period)
    children = add(spm_unit, period, ["mt_tanf_payment_eligible_child"])

    # One filer or one couple are the parents. With several, at least one is.
    unknown_filer = unknown & filer
    together = max_(
        person.tax_unit.sum(unknown_filer), person.marital_unit.sum(unknown_filer)
    )
    one_couple = spm_unit.max(together) == spm_unit.sum(unknown_filer)
    any_shown = spm_unit.any(shown)
    with_children = where(
        any_shown,
        children + spm_unit.sum(shown & paid),
        where(one_couple, size, children + ~spm_unit.any(unknown_filer & ~paid)),
    )

    # Without a child, only a woman in the last months of pregnancy is in the
    # case. ARM 37.78.406(4) deems the father's income to her, which the model
    # doesn't work out, so another adult's income leaves the amount open.
    tanf = parameters(period).gov.states.mt.dhs.tanf
    due = person("is_pregnant", year) & (
        person("current_pregnancy_month", period) >= tanf.pregnancy_month
    )
    unearned = person("mt_tanf_gross_unearned_income_person", period)
    gross = person("mt_tanf_gross_earned_income_person", period) + unearned
    open_income = spm_unit.any(filer & ~due & (gross > 0))
    without_children = where(open_income, 0, spm_unit.sum(due & paid))
    has_child = spm_unit.any(child & ~person("is_in_foster_care", period))
    least = where(has_child, with_children, without_children).astype(int)
    doubt = least < size

    # A couple can also claim a grown daughter and her child. Then the case is
    # hers, with only her own and the children's income.
    claimed_adult = (
        unknown
        & ~filer
        & spm_unit.project(has_child & ~any_shown & (size - children > 1))
    )
    if period.start < instant("2023-07-01"):
        return where(doubt | spm_unit.any(claimed_adult), 0, np.inf)

    table = tanf.income_standards.cash_standards_table

    def grant(members, gross_income, countable_income):
        row = clip(members, 1, tanf.max_unit_size).astype(int)
        passes = (
            (members > 0)
            & (gross_income <= table.gross[row])
            & (countable_income <= table.benefit[row])
        )
        return where(passes, max_(table.payment[row] - countable_income, 0), 0)

    smallest = grant(
        least,
        spm_unit("mt_tanf_gross_income", period),
        _combined_income_before_child_support(spm_unit, period),
    )
    countable = person("mt_tanf_earned_income_after_disregard_person", period) + (
        unearned
    )
    paid_child = paid & child
    own_case = grant(
        spm_unit.project(children) + paid,
        person.spm_unit.sum(paid_child * gross) + paid * gross,
        person.spm_unit.sum(paid_child * countable) + paid * countable,
    )
    return min_(
        where(doubt, smallest, np.inf),
        spm_unit.min(where(claimed_adult, own_case, np.inf)),
    )
