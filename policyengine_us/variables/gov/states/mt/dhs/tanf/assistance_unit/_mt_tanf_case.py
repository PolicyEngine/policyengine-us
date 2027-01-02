"""Who the entries place in a Montana TANF case.

Manual 201-1 and ARM 37.78.208: the case holds the minor children, their
parents and a parent's spouse. A grandparent, a grown child or another adult
in the home stays out, and so does their income. Tax roles alone can't tell
such an adult from a parent. The parent ids and own_children_in_household can.

A relative who raises a child without a parent in the home can join the case.
The relative's spouse can't, but part of the spouse's income counts.

Parent ids can place one adult outside and still leave the case open, or show
two families in one home. Such a home keeps the grant for everybody in it, which
needs enough paid hours. Only a home without that grant gets the new case's.
"""

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_core.periods import instant
from policyengine_us.variables.gov.states.mt.dhs.tanf.income.earned.mt_tanf_earned_income_after_disregard_person import (
    earned_after_disregards,
)
from policyengine_us.variables.gov.states.mt.dhs.tanf.income.mt_tanf_countable_income import (
    case_countable_income,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    household_member_indices,
    linked_child_count,
)


def _resident_parents(person, year, child):
    """Resolve a remaining own-child count only to its sole possible child."""
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    adult = person("is_adult", year)
    own = person("own_children_in_household", year)
    if own.any():
        remaining = adult & (own - linked_child_count(person, year) == 1)
        age = person("age", year)
        space1 = person("parent_1_id", year) == 0
        space2 = person("parent_2_id", year) == 0
        # A grown child or a child in another SPM unit can explain the count.
        possible = np.zeros(person.count, dtype=int)
        target = np.full(person.count, -1, dtype=int)
        row = np.arange(person.count)
        for member in household_member_indices(person):
            fits = (
                remaining
                & (member >= 0)
                & (age - age[member] >= PARENT_AGE_GAP)
                & (space1 | space2)[member]
                & (first[member] != row)
                & (second[member] != row)
            )
            possible += fits
            target[fits] = member[fits]
        match = (possible == 1) & child[target] & (unit[target] == unit)
        counts = np.bincount(target[match], minlength=person.count)
        # Leave conflicting claims unresolved instead of choosing by row order.
        match &= counts[target] <= (space1.astype(int) + space2)[target]
        if match.any():
            lower = np.full(person.count, person.count, dtype=int)
            np.minimum.at(lower, target[match], row[match])
            upper = np.full(person.count, -1, dtype=int)
            np.maximum.at(upper, target[match], row[match])
            first = where(space1 & (upper >= 0), lower, first)
            second = where(space2 & (~space1 | (counts == 2)), upper, second)
    return first, second


def _parent_pair(person, year, child):
    """Manual 201-1 includes both resident parents regardless of tax roles."""
    first, second = _resident_parents(person, year, child)
    adult = person("is_adult", year)
    unit = person.spm_unit.reference_entity.members_entity_id
    paired = (
        child
        & (first >= 0)
        & (second >= 0)
        & (first != second)
        & adult[first]
        & adult[second]
        & (unit[first] == unit)
        & (unit[second] == unit)
    )
    parents = person.filled_array(False)
    parents[first[paired]] = True
    parents[second[paired]] = True
    return parents, paired


def is_tanf_parent(person, period):
    year = period.this_year
    # A minor parent can lack a tax head role, and a dependent student
    # filing separately can have one. Use the same roles for work and payment.
    filer = person("is_tax_unit_head_or_spouse", year)
    minor_parent = person("is_child", year) & person("is_parent", year)
    child = person("mt_tanf_eligible_child", period)
    if period.start >= instant("2021-07-01"):
        parents, paired = _parent_pair(person, year, child)
        # A filer claiming the parents isn't a third parent for work or payment.
        settled = person.spm_unit.any(paired) & ~person.spm_unit.any(child & ~paired)
        claimant = person.tax_unit.any(parents & ~filer)
        spouse = person.marital_unit.any(parents) | person.tax_unit.any(parents & filer)
        filer = filer & ~(settled & claimant & ~spouse)
        return (filer | minor_parent | parents) & ~child
    # Earlier cases include a dependent only
    # when the same child names the claiming filer as the other parent.
    adult = person("is_adult", year)
    dependent = person("is_tax_unit_dependent", year)
    unit = person.spm_unit.reference_entity.members_entity_id
    tax = person.tax_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    together = (
        child
        & (first >= 0)
        & (second >= 0)
        & adult[first]
        & adult[second]
        & (unit[first] == unit)
        & (unit[second] == unit)
        & (tax[first] == tax[second])
    )
    claimed = person.filled_array(False)
    for parent, other in ((first, second), (second, first)):
        claimed[parent[together & filer[other]]] = True
    return (filer | minor_parent | (claimed & dependent)) & ~child


def _on_ssi(person, period):
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def income_excluded(person, period):
    """ARM 37.78.208(5) excludes these people's own income."""
    return _on_ssi(person, period) | person("is_in_foster_care", period)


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
    joint = person("is_tax_unit_head_or_spouse", year)
    if period.start >= instant("2021-07-01"):
        parents, _ = _parent_pair(person, year, child)
        parent = parent | parents
        spouse = joint & person.tax_unit.any(joint & parent)
    else:
        spouse = person.tax_unit.any(filer & parent)
    spouse = spouse | person.marital_unit.any(parent)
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


def _support_paid(person, period):
    return max_(person("mt_tanf_qualifying_child_support", period), 0)


def case_support_paid(spm_unit, period, support, income):
    """Limit a claiming relative's deduction to the relatives' own income.

    ARM 37.78.406(3) allows support paid by members. The model still
    counts the filer in place of the child's nonfiling parent.
    """
    if period.start < instant("2021-07-01") or not support.any():
        return spm_unit.sum(support)
    person = spm_unit.members
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    filer = person("is_tax_unit_head_or_spouse", year)
    first, second = co_resident_parent_indices(person, year)
    nonfiler = person("is_adult", year) & ~filer
    parent_home = ((first >= 0) & nonfiler[first]) | ((second >= 0) & nonfiler[second])
    # Keep the existing deduction where the parent receives SSI or
    # the filer could have a child of their own.
    parent = linked_child_count(person, year, child) > 0
    uncertain = child & ~parent_home
    claims = filer & person.tax_unit.any(child) & ~person.tax_unit.any(uncertain)
    through_parent = _through_parent(person, year, parent & nonfiler, first, second)
    related = _couple_sum(person, filer & through_parent) > 0
    both_named = ~person.tax_unit.any(_child_with_unnamed_parent(person, period))
    relative = (
        claims
        & ~shown_parent(person, period)
        & (
            person("own_children_in_household", year)
            <= linked_child_count(person, year)
        )
        & (related | both_named)
        & ~person.spm_unit.any(parent & _on_ssi(person, period))
    )
    limit = max_(spm_unit.sum(relative * income), 0)
    return spm_unit.sum(~relative * support) + min_(
        spm_unit.sum(relative * support), limit
    )


def _deemed_income(person, period, tanf, gross_income):
    """Income that counts for the case of a spouse or of the unborn child's mother.

    Manual 603-1 and ARM 37.78.406(5) take off a work expense, the net monthly
    income standard for one person and child support paid. ARM 37.78.208(5)
    leaves out the income of a person on SSI.
    """
    one = np.ones(len(gross_income), dtype=int)
    net_standard = tanf.income_standards.cash_standards_table.net[one]
    expense = tanf.income.deductions.deemed_income_expense.amount
    # Manual 603-1 names payments of alimony beside child support.
    alimony = max_(person("alimony_expense", period.this_year), 0) / MONTHS_IN_YEAR
    paid_out = _support_paid(person, period) + alimony
    left = gross_income - expense - net_standard - paid_out
    return where(income_excluded(person, period), 0, max_(left, 0))


def case_unearned_income(person, period, sources, couple=None):
    """ARM 37.78.208(1) and manual 501-1 count support once for the children."""
    # Manual 501-1 counts retired pay and survivor benefits once. Restore
    # annual cents before combining the parts or dividing by twelve.
    year = period.this_year
    parts = [
        name for name in sources.unearned if name.startswith("military_retirement_")
    ]
    income = add(
        person, period, [name for name in sources.unearned if name not in parts]
    )

    def annual_cents(name):
        return np.rint(person(name, year).astype(np.float64) * 100)

    military = np.zeros(person.count, dtype=np.float64)
    for part in parts:
        military += annual_cents(part)
    total = "military_retirement_income"
    if has_input_for_period(person.simulation, total, year):
        military += max_(annual_cents(total) - military, 0)
    income = income + military / (100 * MONTHS_IN_YEAR)
    excluded = income_excluded(person, period)
    received = person("child_support_received", period)
    # The age limits of an eligible child start in July 2009.
    if not received.any():
        return where(excluded, 0, income)
    if period.start < instant("2009-07-01"):
        # Income only. Keep a child's support on the SSI parent who received it.
        child = person("is_child", year) & ~excluded
        unit = person.spm_unit.reference_entity.members_entity_id
        parent = person.filled_array(False)
        for index in _resident_parents(person, year, child):
            linked = child & (index >= 0) & (unit[index] == unit)
            parent[index[linked]] = True
        collector = parent & _on_ssi(person, period) & person("is_adult", year)
        return where(excluded, where(collector, received, 0), income)
    if couple is None:
        couple = _relative_couple(person, period)
    # Remove it before deeming or excluding either spouse. Share it among
    # their claimed children so it stays in the case even if neither joins.
    child = person("mt_tanf_eligible_child", period) & person.tax_unit.any(couple)
    support = couple * received
    share = person.spm_unit.sum(support) / max_(person.spm_unit.sum(child), 1)
    income = income - support + child * share

    # A parent can collect support for a child even when SSI keeps
    # the parent out. Leave receipts recorded on the child in place.
    eligible = person("mt_tanf_eligible_child", period)
    collector = excluded & ~couple & ~eligible & (received != 0)
    if collector.any():
        # A grown daughter on SSI outside the case may receive her own
        # support. Without a link, the fallback can still count her $1,800
        # against a mother and two younger children ($8,700 to $6,900).
        placed, _ = _placed_elsewhere(person, period)
        cares = (person("own_children_in_household", year) > 0) | (
            linked_child_count(person, year, eligible) > 0
        )
        collector = collector & (cares | ~placed)
    if collector.any():
        # Use the same family links as the separate-grant calculation.
        # Restrict them to this assistance household even on a shared return.
        unit = person.spm_unit.reference_entity.members_entity_id
        _, family = np.unique(
            np.stack((unit, _families(person, period)), axis=1),
            axis=0,
            return_inverse=True,
        )
        # Support entered on an SSI parent counts in full for the children
        # in the grant. A grandparent may claim the only child, leaving no
        # link to the collector. In that case use the children in this unit.
        on_ssi = _on_ssi(person, period)
        included = eligible & ~excluded
        children = np.bincount(family, weights=included)
        support = collector * on_ssi * received
        receipts = np.bincount(family, weights=support)
        income = income + included * (receipts / max_(children, 1))[family]
        # A family with only excluded children still has a known recipient.
        children = np.bincount(family, weights=eligible)
        unlinked = person.spm_unit.sum(where(children[family] == 0, support, 0))
        income = income + included * unlinked / max_(person.spm_unit.sum(included), 1)

        receipts = np.bincount(family, weights=collector * ~on_ssi * received)
        income = income + eligible * (receipts / max_(children, 1))[family]
    # Receipts entered directly on an excluded child stay excluded.
    return where(excluded, 0, income)


def _amounts(person, period, parameters, outside, deemed):
    """What each person brings to a case without the adults who are outside.

    Returns earnings, earnings after the disregards, other income and child
    support paid. An outside adult only brings the income deemed from them.
    """
    income = parameters(period).gov.states.mt.dhs.tanf.income
    no_earnings = outside | income_excluded(person, period)
    if period.start >= instant("2009-07-01"):
        # The month in which mt_tanf_gross_earned_income_person starts this rule.
        no_earnings = no_earnings | attends_school(person, period)
    earned = where(no_earnings, 0, add(person, period, income.sources.earned))
    unearned = where(
        outside, deemed, case_unearned_income(person, period, income.sources)
    )
    support = where(outside, 0, _support_paid(person, period))
    after_disregards = earned_after_disregards(earned, income.deductions)
    return earned, after_disregards, unearned, support


def dependent_care(spm_unit, period, parameters, outside):
    """ARM 37.78.406(2)(c) limits expenses and the cap to care recipients."""
    person = spm_unit.members
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    adult = person("is_adult", year) & person("is_incapable_of_self_care", year)
    # No dependency requirement. Keep a spouse's costs whichever relative
    # joins, and everybody's costs when the whole household counts.
    excluded = adult & outside
    if excluded.any():
        placed, _ = _placed_elsewhere(person, period)
        excluded = excluded & placed
    foster = child & person("is_in_foster_care", period)
    # A bill on the payer cannot be for an included adult if all are outside.
    all_out = spm_unit.any(excluded) & ~spm_unit.any(adult & ~excluded)
    recipient = where(spm_unit.project(all_out), child & ~foster, ~excluded)
    care = person("care_expenses", period)
    adult_cost = spm_unit.sum(recipient * care)
    child_cost = spm_unit("childcare_expenses", period)
    p = parameters(period).gov.states.mt.dhs.tanf.income.deductions.dependent_care
    pooled = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year) > 0
    bills = person("pre_subsidy_childcare_expenses", year)
    total = spm_unit.sum(bills)
    itemized = ~pooled & (total > 0)
    # Manual 602-1. A payer's bill or an unallocated subsidy leaves the
    # split unknown. Compare annual amounts within each assistance unit.
    if period.start >= instant("2018-01-01"):
        paid = spm_unit("childcare_expenses", year)
        known = itemized & (
            np.rint(total * 100) == np.rint(paid.astype(np.float64) * 100)
        )
        known &= ~spm_unit.any((~child & (bills > 0)) | (~child & ~adult & (care > 0)))
        individual = spm_unit.sum(
            (child & ~foster) * min_(bills / MONTHS_IN_YEAR + care, p.amount)
        )
        adults = adult & ~child & ~excluded
        individual += min_(spm_unit.sum(adults * care), p.amount * spm_unit.sum(adults))
    # Candidate: us-mt:tanf-care-costs-of-a-child-outside-the-case
    # A household total can be split evenly by the model. Only individual
    # bills identify a foster child's share of what the family actually paid.
    if foster.any() and not has_input_for_period(
        spm_unit.simulation, "childcare_expenses", year
    ):
        share = spm_unit.sum(foster * bills) / where(total > 0, total, 1)
        child_cost = where(itemized, child_cost * (1 - share), child_cost)
        child = child & ~(foster & spm_unit.project(itemized))
    cap = p.amount * spm_unit.sum(child | (adult & ~excluded))
    deduction = min_(child_cost + adult_cost, cap)
    if period.start < instant("2018-01-01"):
        return deduction
    return where(known, individual, deduction)


def _case_grant(person, period, parameters, outside, deemed):
    """Grant for the children and all filers who aren't outside, from July 2023."""
    home = person.spm_unit
    child = person("mt_tanf_eligible_child", period)
    member = (child & ~outside) | (is_tanf_parent(person, period) & ~outside)
    member = member & person("mt_tanf_payment_eligible_requirements", period)
    earned, after_disregards, unearned, support = _amounts(
        person, period, parameters, outside, deemed
    )
    other = max_(home.sum(unearned), 0)
    countable = case_countable_income(
        home.sum(after_disregards),
        home.reference_entity.project(
            dependent_care(home.reference_entity, period, parameters, outside)
        ),
        other,
        home.reference_entity.project(
            case_support_paid(
                home.reference_entity,
                period,
                member * support,
                member * (after_disregards + unearned),
            )
        ),
    )
    tanf = parameters(period).gov.states.mt.dhs.tanf
    return _grant(tanf, home.sum(member), home.sum(earned) + other, countable)


def _relatives_grants(person, period, parameters, relative, outside):
    """Grant if this relative joins the children's case, and if neither relative does.

    Manual 201-1: a relative who isn't the child's parent may ask to be
    included. The spouse can't be, but the spouse's income is deemed.
    """
    tanf = parameters(period).gov.states.mt.dhs.tanf
    child = person("mt_tanf_eligible_child", period)
    paid = person("mt_tanf_payment_eligible_requirements", period)
    earned, after_disregards, unearned, support = _amounts(
        person, period, parameters, person.filled_array(False), 0
    )
    unit = person.spm_unit.reference_entity
    care = unit.project(dependent_care(unit, period, parameters, outside))

    def grant(joins, spouse_income):
        members = person.spm_unit.sum(child & paid) + joins

        def in_case(amount):
            return person.spm_unit.sum(child * amount) + joins * amount

        other = max_(in_case(unearned) + spouse_income, 0)
        countable = case_countable_income(
            in_case(after_disregards), care, other, in_case(paid * support)
        )
        return _grant(tanf, members, in_case(earned) + other, countable)

    deemed = relative * _deemed_income(person, period, tanf, earned + unearned)
    spouse_income = _couple_sum(person, deemed) - deemed
    joined = where(relative & paid, grant(1, spouse_income), 0)
    return joined, grant(0, 0)


def _relative_couple(person, period):
    """Couples raising a child whose two parent ids point outside the home."""
    if period.start < instant("2023-07-01"):
        return person.filled_array(False)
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
    return relative & (_couple_sum(person, pregnant | other_child) == 0)


def _relatives(person, period, parameters, placed):
    """Choose the highest grant and deem income from the spouse who stays out."""
    nobody = person.filled_array(False)
    relative = _relative_couple(person, period)
    if not relative.any():
        return nobody, nobody, person.filled_array(0)

    joined, neither = _relatives_grants(
        person, period, parameters, relative, placed & ~relative
    )
    row = np.arange(person.count)
    spouse_joined = _couple_sum(person, relative * joined) - relative * joined
    spouse_row = _couple_sum(person, relative * row) - relative * row
    better = (joined > spouse_joined) | ((joined == spouse_joined) & (row < spouse_row))
    joins = relative & (joined > neither) & better
    outside = relative & ~joins
    tanf = parameters(period).gov.states.mt.dhs.tanf
    sources = tanf.income.sources
    gross = add(person, period, sources.earned) + case_unearned_income(
        person, period, sources, relative
    )
    with_relative = outside & (_couple_sum(person, joins) > 0)
    deemed = _deemed_income(person, period, tanf, gross)
    return relative, outside, where(with_relative, deemed, 0)


def _beside_expecting_woman(person, period, parameters):
    """The other adult in a home of two with a woman in her last months.

    Manual 201-1: without an eligible child the case is the pregnant woman
    alone. Her husband's income is deemed. Without an entered month of
    pregnancy the home keeps the test of paid hours.
    """
    # The table of standards for one person starts here.
    if period.start < instant("2023-07-01"):
        return person.filled_array(False)
    filer = is_tanf_parent(person, period) & person(
        "mt_tanf_payment_eligible_requirements", period
    )
    first_month = parameters(period).gov.states.mt.dhs.tanf.pregnancy_month
    due = (
        filer
        & person("is_pregnant", period.this_year)
        & (person("current_pregnancy_month", period) >= first_month)
    )
    other = filer & ~person("mt_tanf_demographic_eligible_person", period)
    home = person.spm_unit
    pair = (home.nb_persons() == 2) & (home.sum(due) == 1) & (home.sum(other) == 1)
    return pair & other


def _parent_or_child_of(person, period, people):
    """Whom the parent ids make a parent or a child of one of these people.

    Only links within an SPM unit count, because each unit has its own case.
    """
    unit = person.spm_unit.reference_entity.members_entity_id
    related = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period.this_year):
        here = (parent >= 0) & (unit[parent] == unit)
        related |= here & people[parent]
        related[parent[here & people]] = True
    return related


def _outside_the_childrens_case(person, period, parameters):
    """Adults who aren't in the children's case, and the income deemed from them."""
    placed, relative = _placed_elsewhere(person, period)
    couple, outside, deemed = _relatives(person, period, parameters, placed)
    outside = where(couple, outside, placed)
    if not outside.any():
        return outside, deemed
    # An open case, or two families in one home: everybody counts as long as
    # that gives a grant.
    keeps_everybody = _paid_with_everybody(person, period, parameters) & _is_open(
        person, period, parameters, outside, deemed, relative
    )
    return outside & ~keeps_everybody, where(keeps_everybody, 0, deemed)


def child_outside_family(person, period, parameters):
    """A child whom the parent can leave out.

    Manual 201-1 leaves out an unrelated child. It doesn't require a related
    child other than a sibling, but all children for whom aid is requested
    share one unit.
    """
    if period.start < instant("2023-07-01"):
        return person.filled_array(False)
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    complete = (first != 0) & (second != 0) & (first != second)
    home = person.spm_unit
    if not (child & complete).any():
        return person.filled_array(False)
    a, b = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    resident = ((a >= 0) & (unit[a] == unit)) | ((b >= 0) & (unit[b] == unit))
    # Leave relative-only cases and incomplete family links unchanged.
    outside = (
        child
        & ~resident
        & home.any(child & resident)
        & ~home.any(child & ~complete)
        & (home.sum(~child) == 1)
        & ~person("is_parent", year)
        & (linked_child_count(person, year) == 0)
        & (person("own_children_in_household", year) == 0)
    )
    for other in group_member_indices(home):
        sibling = (
            (first == first[other])
            | (first == second[other])
            | (second == first[other])
            | (second == second[other])
        )
        outside &= ~((other >= 0) & child[other] & resident[other] & sibling)
    if not outside.any():
        return outside
    nobody = person.filled_array(False)
    better = _case_grant(person, period, parameters, outside, 0) > _case_grant(
        person, period, parameters, nobody, 0
    )
    related = person("is_related_to_head_or_spouse", year)
    return outside & (~related | better)


def outside_case(person, period, parameters):
    """Adults who aren't in the case, and the income deemed from them."""
    outside, deemed = _outside_the_childrens_case(person, period, parameters)
    outside = outside | child_outside_family(person, period, parameters)
    beside = _beside_expecting_woman(person, period, parameters)
    if not beside.any():
        return outside, deemed
    nobody = person.filled_array(False)
    earned, _, unearned, _ = _amounts(person, period, parameters, nobody, 0)
    tanf = parameters(period).gov.states.mt.dhs.tanf
    income = _deemed_income(person, period, tanf, earned + unearned)
    woman = ~beside & person.spm_unit.any(beside)
    income = where(_parent_or_child_of(person, period, woman), 0, income)
    return outside | beside, where(beside, income, deemed)


def _paid_with_everybody(person, period, parameters):
    """Homes that get a grant if everybody counts, which needs enough paid hours."""
    enough_hours = person.spm_unit("mt_tanf_meets_work_requirements", period)
    if period.start < instant("2023-07-01"):
        return enough_hours
    nobody = person.filled_array(False)
    return enough_hours & (_case_grant(person, period, parameters, nobody, 0) > 0)


def _is_open(person, period, parameters, outside, deemed, relative):
    """Homes where the ids place an adult outside but don't settle one lawful case."""
    home = person.spm_unit
    child = person("mt_tanf_eligible_child", period)
    paid = person("mt_tanf_payment_eligible_requirements", period)
    filer = is_tanf_parent(person, period)
    shown = shown_parent(person, period)
    any_shown = home.any(shown)
    earned, _, unearned, _ = _amounts(person, period, parameters, outside, deemed)
    has_income = earned + unearned > 0

    # Another adult can be the child's second parent or a friend. A pregnant
    # relative can have a case of her own.
    unknown = ~child & ~shown & ~outside
    pregnant = unknown & person("mt_tanf_demographic_eligible_person", period)
    unplaced = pregnant | (unknown & any_shown & (filer | has_income))
    # The model counts an ineligible child's income in a pregnant
    # woman's own case, which ARM 37.78.208 doesn't name.
    helped_child = child & person("mt_tanf_demographic_eligible_person", period)
    left_out = child & ~home.any(helped_child)
    unsettled = home.any(unplaced | (left_out & has_income))

    # Candidate: us-mt:tanf-relative-with-option-to-join
    # A relative can join the case of a child whose parent at home isn't paid
    # (ARM 37.78.103(22)), or can't because the parent is there (manual 201-1).
    child_only = ~home.any(filer & paid & ~outside)
    can_join = child_only & home.any(relative & filer & paid)
    # One relative can stay out of the case (manual 201-1), or her income counts
    # either way (ARM 37.78.103(22) and .402(2)).
    if period.start < instant("2023-07-01"):
        several = _several(person, period, _families(person, period))
        can_stay_out = ~any_shown | several
    else:
        alone = _case_grant(person, period, parameters, ~child, 0)
        joined = _case_grant(person, period, parameters, outside, deemed)
        can_stay_out = ~any_shown & (alone > joined)

    spm_unit = home.reference_entity
    least = least_grant(spm_unit, period, parameters, outside, deemed)
    return unsettled | can_join | can_stay_out | spm_unit.project(least < np.inf)


def _families(person, period):
    """One number for the children and filers of each family.

    Children share a family with the parents whom their ids name and with a
    filer who claims them in a parent's place. Through these adults and their
    spouses they share it with half-siblings and stepsiblings.
    """
    child = person("mt_tanf_eligible_child", period)
    filer = is_tanf_parent(person, period)
    first, second = co_resident_parent_indices(person, period.this_year)
    claimed = child & ~_names_filer(person, period)
    links = ((person.tax_unit, claimed | filer), (person.marital_unit, filer))
    # Everybody starts as a family and takes the lowest number among the links.
    family = np.arange(person.count, dtype=float)
    while True:
        before = family
        for parent in (first, second):
            named = child & (parent >= 0)
            joint = np.minimum(family, family[parent])
            family = where(named, joint, family)
            lowest = np.full(person.count, np.inf)
            np.minimum.at(lowest, parent[named], joint[named])
            family = np.minimum(family, lowest)
        for group, linked in links:
            lowest = group.min(where(linked, family, np.inf))
            family = where(linked, np.minimum(family, lowest), family)
        if np.array_equal(family, before):
            return family.astype(int)


def _several(person, period, family):
    """Homes where the children belong to more than one of these families."""
    child = person("mt_tanf_eligible_child", period)
    lowest = person.spm_unit.min(where(child, family, np.inf))
    return person.spm_unit.any(child & (family > lowest))


def _separate_grants(person, period, parameters, outside, deemed, own_case):
    """Lowest sum of the grants if each family and each expecting woman has a case.

    Homes with one family and no other filer get an infinite sum. A filer
    without a family can be a child's second parent, so the income of such an
    adult counts in each family's case.
    """
    home = person.spm_unit
    child = person("mt_tanf_eligible_child", period)
    paid = person("mt_tanf_payment_eligible_requirements", period)
    filer = is_tanf_parent(person, period) & ~outside
    family = _families(person, period)
    several = _several(person, period, family)

    def in_family(amount):
        return np.bincount(family, weights=amount, minlength=person.count)[family]

    children = in_family(child)
    member = child | (filer & (children > 0))
    # A family without an eligible child has no case.
    helped = child & person("mt_tanf_demographic_eligible_person", period)
    has_case = in_family(helped) > 0
    earned, after_disregards, unearned, _ = _amounts(
        person, period, parameters, outside, deemed
    )
    can_join = home.any(_child_with_unnamed_parent(person, period))
    loose = ~member & ~outside & can_join

    def counted(amount):
        return in_family(member * amount) + home.sum(loose * amount)

    # The entries don't show which family has the care costs.
    unit = home.reference_entity
    care = where(
        several, 0, unit.project(dependent_care(unit, period, parameters, outside))
    )
    other = max_(counted(unearned), 0)
    countable = case_countable_income(counted(after_disregards), care, other)
    tanf = parameters(period).gov.states.mt.dhs.tanf
    grant = _grant(tanf, in_family(member & paid), counted(earned) + other, countable)
    total = home.sum(where(child & has_case, grant / max_(children, 1), 0))
    total = total + home.sum(where(member & has_case, 0, own_case))
    unplaced = filer & ~member & ~shown_parent(person, period)
    return where(several | home.any(unplaced), total, np.inf)


def _names_filer(person, period):
    """Whether a person's ids name a filer in the home."""
    filer = is_tanf_parent(person, period)
    first, second = co_resident_parent_indices(person, period.this_year)
    return ((first >= 0) & filer[first]) | ((second >= 0) & filer[second])


def _through_parent(person, year, shown, first, second):
    """The known parent's children, parents and siblings in the home."""

    def child_of(people):
        return ((first >= 0) & people[first]) | ((second >= 0) & people[second])

    parent_of_shown = linked_child_count(person, year, shown) > 0
    return child_of(shown) | parent_of_shown | child_of(parent_of_shown)


def _placed_elsewhere(person, period):
    """Adults whom the parent ids place elsewhere in the family or outside it.

    Also returns who of them is a relative of the child or a relative's spouse.
    """
    # The edition of manual 201-1 used here took effect on July 1, 2021.
    if period.start < instant("2021-07-01"):
        return person.filled_array(False), person.filled_array(False)
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    filer = is_tanf_parent(person, period)
    first, second = co_resident_parent_indices(person, year)
    linked = linked_child_count(person, year)
    _, paired = _parent_pair(person, year, child)
    both_named = ~person.spm_unit.any(
        _child_with_unnamed_parent(person, period) & ~paired
    )
    shown = shown_parent(person, period)

    # A parent id can stay empty, which means unknown. So an adult's own parent
    # or child in the home places the adult only through the child's known
    # parent: as the known parent's grown child, parent or sibling.
    through_parent = _through_parent(person, year, shown, first, second)
    # A filer who claims a child stands in for a parent, unless the child's
    # ids name another filer in the home.
    claims_child = filer & person.tax_unit.any(
        child & ~paired & ~_names_filer(person, period)
    )
    # Who is married to an adult in the case isn't outside, on whatever return.
    married_in = person.marital_unit.any(~child & (shown | claims_child))
    may_be_outside = (
        person("is_adult", year)
        & ~child
        & person.spm_unit.any(child)
        & (person("own_children_in_household", year) <= linked)
        & ~shown
        & ~claims_child
        & ~married_in
        # A pregnant woman can have a case of her own.
        & ~person("mt_tanf_demographic_eligible_person", period)
    )
    # The spouse of a relative who is outside is outside too: the husband of the
    # child's grandmother isn't the child's father. A joint return or the marital
    # unit shows the spouse.
    relative = may_be_outside & through_parent
    joint = person("is_tax_unit_head_or_spouse", year)
    joint_filer = joint & person.tax_unit.any(joint & relative)
    spouse = joint_filer | person.marital_unit.any(relative)
    relative = may_be_outside & (through_parent | spouse)
    return relative | (may_be_outside & both_named), relative


def least_grant(spm_unit, period, parameters, outside, deemed):
    """Lowest grant of the cases that the entries allow, infinite if there is one case.

    The adults who are outside the case, and the income deemed from them, are
    those of outside_case.
    """
    person = spm_unit.members
    year = period.this_year
    child = person("mt_tanf_eligible_child", period)
    paid = person("mt_tanf_payment_eligible_requirements", period)
    filer = is_tanf_parent(person, period)
    shown = shown_parent(person, period)
    unknown = ~child & ~shown & ~outside
    children = add(spm_unit, period, ["mt_tanf_payment_eligible_child"])
    size = children + spm_unit.sum(filer & paid & ~outside)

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
    # in the case. In larger homes the model still counts her husband too
    # and includes another adult's income.
    tanf = parameters(period).gov.states.mt.dhs.tanf
    due = person("is_pregnant", year) & (
        person("current_pregnancy_month", period) >= tanf.pregnancy_month
    )
    earned, after_disregards, unearned, _ = _amounts(
        person, period, parameters, outside, deemed
    )
    gross = earned + unearned
    open_income = spm_unit.any(filer & ~due & (gross > 0))
    without_children = where(open_income, 0, spm_unit.sum(due & paid))
    has_child = spm_unit.any(
        child & person("mt_tanf_demographic_eligible_person", period)
    )
    least = where(has_child, with_children, without_children).astype(int)

    # ARM 37.78.406(2)(c) takes off care costs only for members of the case and
    # for those whom SSI keeps out of it. Pooled bills can include other children.
    on_ssi = _on_ssi(person, period)
    helped_child = child & person("mt_tanf_demographic_eligible_person", period)
    helped_adult = filer & ~outside & (paid | on_ssi)
    helped_adult = helped_adult & person("is_incapable_of_self_care", year)
    care = dependent_care(spm_unit, period, parameters, outside)
    most_care = tanf.income.deductions.dependent_care.amount * spm_unit.sum(
        helped_child | helped_adult
    )
    doubt = (least < size) | (care > most_care)

    # A couple can also claim a grown daughter and her child. Then the case is
    # hers, with only her own and the children's income. So can one filer, which
    # matters if the daughter isn't paid: then the child is the only member.
    age = person("age", year)
    unnamed = _child_with_unnamed_parent(person, period)
    youngest = person.spm_unit.min(where(unnamed, age, np.inf))
    oldest = person.spm_unit.max(where(unnamed, age, -np.inf))
    can_be_parent = (age - youngest >= 12) & (age - oldest <= 50)
    claimed_adult = (
        unknown
        & ~filer
        & spm_unit.project(has_child & ~any_shown)
        & (spm_unit.project(size - children > 1) | (~paid & can_be_parent))
    )
    # A couple who claim a child can be relatives. Then only one of them can be
    # in the case. That matters if the children have income or aren't all paid.
    couple = _claiming_couple(person, unknown_filer, child)
    relatives = has_child & spm_unit.any(couple)
    if period.start < instant("2023-07-01"):
        # Before the January 2015 demographic formula, keep the hours
        # test if only children in paid foster care qualify the family.
        if period.start < instant("2015-01-01"):
            foster = person("is_in_foster_care", period)
            only_foster = has_child & ~spm_unit.any(helped_child & ~foster)
            doubt = doubt | (only_foster & ~spm_unit.any(due & paid))
        # A child's farm rent or survivors' benefits only lower the grant. They
        # don't bring the hours test back, because the family can be the parents.
        added = person("mt_tanf_farm_rent_and_survivor_benefits", period)
        relatives = relatives & spm_unit.any(child & (~paid | (gross > added)))
        doubt = doubt | relatives | spm_unit.any(claimed_adult)
        # A family without an eligible child has no case of its own.
        several = _several(person, period, _families(person, period))
        doubt = doubt | spm_unit.any(several & child & ~helped_child)
        return where(doubt, 0, np.inf)

    joined, neither = _relatives_grants(person, period, parameters, couple, outside)
    relatives_case = spm_unit.max(where(couple, max_(joined, neither), 0))
    # Child support paid isn't taken off here. That can only lower the result.
    other = max_(spm_unit.sum(unearned), 0)
    smallest = _grant(
        tanf,
        least,
        spm_unit.sum(earned) + other,
        case_countable_income(
            spm_unit.sum(after_disregards), min_(care, most_care), other
        ),
    )
    countable = after_disregards + unearned
    # ARM 37.78.406(4) to (6): the father's income is deemed to the woman.
    own_earned, _, own_unearned, _ = _amounts(
        person, period, parameters, person.filled_array(False), 0
    )
    father = ~child & ~due & ~_parent_or_child_of(person, period, due)
    from_father = person.spm_unit.sum(
        father * _deemed_income(person, period, tanf, own_earned + own_unearned)
    )
    her_countable = countable + from_father - _support_paid(person, period)
    pregnant_case = where(
        due & paid,
        _grant(tanf, due * 1, gross + from_father, max_(her_countable, 0)),
        0,
    )
    smallest = where(has_child, smallest, spm_unit.max(pregnant_case))
    # ARM 37.78.402(7) counts the income of a parent or child who lacks a
    # qualified status, and .208(5) leaves out that of a person on SSI.
    counted_child = child & ~on_ssi
    own_case = _grant(
        tanf,
        spm_unit.project(children) + paid,
        person.spm_unit.sum(counted_child * gross) + ~on_ssi * gross,
        person.spm_unit.sum(counted_child * countable) + ~on_ssi * countable,
    )
    separate = _separate_grants(
        person, period, parameters, outside, deemed, pregnant_case
    )
    return min_(
        min_(where(doubt, smallest, np.inf), where(relatives, relatives_case, np.inf)),
        min_(
            spm_unit.min(where(claimed_adult, own_case, np.inf)),
            spm_unit.min(separate),
        ),
    )
