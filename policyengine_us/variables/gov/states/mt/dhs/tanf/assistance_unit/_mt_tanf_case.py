"""Who the entries place in a Montana TANF case.

Manual 201-1 and ARM 37.78.208: the case holds the minor children, their
parents and a parent's spouse. A grandparent, a grown child or another adult
in the home stays out, and so does their income. Tax roles alone can't tell
such an adult from a parent. The parent ids and own_children_in_household can.

A relative who raises a child without a parent in the home can join the case.
The relative's spouse can't, but part of the spouse's income counts.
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


def attends_school(person, period):
    """Children in elementary or high school, whose earnings don't count."""
    child = person("mt_tanf_eligible_child", period)
    attendance = person("mt_tanf_school_attendance", period)
    status = attendance.possible_values
    # TANF 502-1 requires elementary or high school attendance. Equivalent
    # training alone can qualify a child for the unit but not this exclusion.
    attending = where(
        attendance == status.USE_ANNUAL,
        person("is_in_k12_school", period.this_year),
        attendance != status.NONE,
    )
    return child & attending


def _couple_sum(person, amount):
    """Sum over a filer and the spouse, on one return or on two."""
    return max_(person.tax_unit.sum(amount), person.marital_unit.sum(amount))


def _claiming_couple(person, filer, children):
    """Couples among these filers with one of these children on a return of theirs."""
    claims = filer & person.tax_unit.any(children)
    couple = (_couple_sum(person, filer) == 2) & (_couple_sum(person, claims) > 0)
    return filer & couple


def _grant(tanf, members, gross_income, countable_income):
    table = tanf.income_standards.cash_standards_table
    row = clip(members, 1, tanf.max_unit_size).astype(int)
    passes = (
        (members > 0)
        & (gross_income <= table.gross[row])
        & (countable_income <= table.benefit[row])
    )
    return where(passes, max_(table.payment[row] - countable_income, 0), 0)


def _deemed_income(tanf, gross_income):
    """Income that counts for the case of a spouse or of the unborn child's mother.

    Manual 603-1 and ARM 37.78.406(5) take off a work expense and the net
    monthly income standard for one person.
    """
    one = np.ones(len(gross_income), dtype=int)
    net_standard = tanf.income_standards.cash_standards_table.net[one]
    expense = tanf.income.deductions.deemed_income_expense.amount
    return max_(gross_income - expense - net_standard, 0)


def _relatives_grants(person, period, parameters, relative):
    """Grant if this relative joins the children's case, and if neither relative does.

    Manual 201-1: a relative who isn't the child's parent may ask to be
    included. The spouse can't be, but the spouse's income is deemed.
    """
    tanf = parameters(period).gov.states.mt.dhs.tanf
    child = person("mt_tanf_eligible_child", period)
    paid = person("mt_tanf_payment_eligible_requirements", period)
    earned = add(person, period, tanf.income.sources.earned)
    earned = where(attends_school(person, period), 0, earned)
    unearned = add(person, period, tanf.income.sources.unearned)
    p = tanf.income.deductions
    remainder = max_(earned - p.work_related_expense.amount, 0)
    after_disregards = remainder * (1 - p.earned_income_disregard.percentage)
    care = person.spm_unit("mt_tanf_dependent_care_deduction", period)

    def grant(joins, spouse_income):
        members = person.spm_unit.sum(child & paid) + joins

        def in_case(amount):
            return person.spm_unit.sum(child * amount) + joins * amount

        other = in_case(unearned) + spouse_income
        countable = max_(in_case(after_disregards) - care, 0) + other
        return _grant(tanf, members, in_case(earned) + other, countable)

    deemed = relative * _deemed_income(tanf, earned + unearned)
    spouse_income = _couple_sum(person, deemed) - deemed
    joined = where(relative & paid, grant(1, spouse_income), 0)
    return joined, grant(0, 0)


def _relatives(person, period, parameters):
    """Couples whom the entries show to raise a child without a parent in the home.

    Both of the child's parent ids must name people outside the home. Returns
    the couples, who of them stays out of the case, and the income deemed from
    the spouse of a relative who joins. The case is the one with the highest
    grant, since a relative can also stay out.
    """
    nobody = person.filled_array(False)
    if period.start < instant("2023-07-01"):
        return nobody, nobody, person.filled_array(0)
    child = person("mt_tanf_eligible_child", period)
    first, second = co_resident_parent_indices(person, period.this_year)
    away = child & ~_child_with_unnamed_parent(person, period)
    away = away & (first < 0) & (second < 0)
    filer = is_tanf_parent(person, period) & ~shown_parent(person, period)
    relative = _claiming_couple(person, filer, away)
    # A pregnant woman can have a case of her own, and a child whose parents
    # aren't both named can be the couple's.
    pregnant = filer & person("mt_tanf_demographic_eligible_person", period)
    other_child = filer & person.tax_unit.any(child & ~away)
    relative = relative & (_couple_sum(person, pregnant | other_child) == 0)
    if not relative.any():
        return nobody, nobody, person.filled_array(0)

    joined, neither = _relatives_grants(person, period, parameters, relative)
    row = np.arange(person.count)
    spouse_joined = _couple_sum(person, relative * joined) - relative * joined
    spouse_row = _couple_sum(person, relative * row) - relative * row
    better = (joined > spouse_joined) | ((joined == spouse_joined) & (row < spouse_row))
    joins = relative & (joined > neither) & better
    outside = relative & ~joins
    tanf = parameters(period).gov.states.mt.dhs.tanf
    sources = tanf.income.sources
    gross = add(person, period, sources.earned) + add(person, period, sources.unearned)
    with_relative = outside & (_couple_sum(person, joins) > 0)
    return relative, outside, where(with_relative, _deemed_income(tanf, gross), 0)


def outside_case(person, period, parameters):
    """Adults in the home who aren't in the children's case."""
    relative, outside, _ = _relatives(person, period, parameters)
    return where(relative, outside, _placed_elsewhere(person, period))


def deemed_to_case(person, period, parameters):
    """Income of a relative's spouse that counts although the spouse is outside."""
    _, _, deemed = _relatives(person, period, parameters)
    return deemed


def _placed_elsewhere(person, period):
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
    shown = shown_parent(person, period)

    def child_of(people):
        return ((first >= 0) & people[first]) | ((second >= 0) & people[second])

    # A parent id can stay empty, which means unknown. So an adult's own parent
    # or child in the home places the adult only through the child's known
    # parent: as the known parent's grown child, parent or sibling.
    parent_of_shown = linked_child_count(person, year, shown) > 0
    through_parent = child_of(shown) | parent_of_shown | child_of(parent_of_shown)
    # A filer who claims a child stands in for a parent, unless the child's
    # ids name another filer in the home.
    names_filer = ((first >= 0) & filer[first]) | ((second >= 0) & filer[second])
    claims_child = filer & person.tax_unit.any(child & ~names_filer)
    may_be_outside = (
        person("is_adult", year)
        & ~child
        & person.spm_unit.any(child)
        & (person("own_children_in_household", year) <= linked)
        & ~shown
        & ~claims_child
        # A pregnant woman can have a case of her own.
        & ~person("mt_tanf_demographic_eligible_person", period)
    )
    # The spouse of a relative who is outside is outside too: the husband of the
    # child's grandmother isn't the child's father. A joint return or the marital
    # unit shows the spouse.
    relative = may_be_outside & through_parent
    joint_filer = filer & person.tax_unit.any(filer & relative)
    spouse = joint_filer | person.marital_unit.any(relative)
    return may_be_outside & (through_parent | spouse | both_named)


def least_grant(spm_unit, period, parameters):
    """Lowest grant of the cases that the entries allow, infinite if there is one case."""
    person = spm_unit.members
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    paid = person("mt_tanf_payment_eligible_requirements", period)
    filer = is_tanf_parent(person, period)
    shown = shown_parent(person, period)
    unknown = ~child & ~shown & ~outside_case(person, period, parameters)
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

    # Without an eligible child, only a woman in the last months of pregnancy is
    # in the case. The model counts her husband too, and another adult's income.
    tanf = parameters(period).gov.states.mt.dhs.tanf
    due = person("is_pregnant", year) & (
        person("current_pregnancy_month", period) >= tanf.pregnancy_month
    )
    unearned = person("mt_tanf_gross_unearned_income_person", period)
    gross = person("mt_tanf_gross_earned_income_person", period) + unearned
    open_income = spm_unit.any(filer & ~due & (gross > 0))
    without_children = where(open_income, 0, spm_unit.sum(due & paid))
    has_child = spm_unit.any(
        child & person("mt_tanf_demographic_eligible_person", period)
    )
    least = where(has_child, with_children, without_children).astype(int)
    doubt = least < size

    # A couple can also claim a grown daughter and her child. Then the case is
    # hers, with only her own and the children's income.
    claimed_adult = (
        unknown
        & ~filer
        & spm_unit.project(has_child & ~any_shown & (size - children > 1))
    )
    # A couple who claim a child can be relatives. Then only one of them can be
    # in the case. That matters if the children have income or aren't all paid.
    couple = _claiming_couple(person, unknown_filer, child)
    relatives = has_child & spm_unit.any(couple)
    if period.start < instant("2023-07-01"):
        relatives = relatives & spm_unit.any(child & (~paid | (gross > 0)))
        doubt = doubt | relatives | spm_unit.any(claimed_adult)
        return where(doubt, 0, np.inf)

    joined, neither = _relatives_grants(person, period, parameters, couple)
    relatives_case = spm_unit.max(where(couple, max_(joined, neither), 0))
    smallest = _grant(
        tanf,
        least,
        spm_unit("mt_tanf_gross_income", period),
        _combined_income_before_child_support(spm_unit, period),
    )
    countable = person("mt_tanf_earned_income_after_disregard_person", period) + (
        unearned
    )
    # ARM 37.78.406(4) to (6): the father's income is deemed to the woman.
    others = ~child & ~due
    deemed = person.spm_unit.sum(others * _deemed_income(tanf, gross))
    pregnant_case = where(
        due & paid, _grant(tanf, due * 1, gross + deemed, countable + deemed), 0
    )
    smallest = where(has_child, smallest, spm_unit.max(pregnant_case))
    paid_child = paid & child
    own_case = _grant(
        tanf,
        spm_unit.project(children) + paid,
        person.spm_unit.sum(paid_child * gross) + paid * gross,
        person.spm_unit.sum(paid_child * countable) + paid * countable,
    )
    return min_(
        min_(where(doubt, smallest, np.inf), where(relatives, relatives_case, np.inf)),
        spm_unit.min(where(claimed_adult, own_case, np.inf)),
    )
