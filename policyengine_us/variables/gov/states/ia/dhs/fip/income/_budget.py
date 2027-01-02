from typing import NamedTuple

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    can_apply_apart,
    in_another_family,
    independent_parents,
    is_or_is_married_to,
    lives_with_another,
    lives_with_caretaker,
    names_parent,
    of_child_age,
    own_parents,
    parents_and_stepparents,
    sum_of_own_children,
    younger_at_home,
)
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import (
    drop_third_digit,
    fip_standard,
    is_below,
    monthly_amount,
    share_of,
    storage_error,
    whole_dollar_grant,
    within_limit,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


BUSINESS_SOURCES = [
    "self_employment_income_before_lsr",
    "sstb_self_employment_income_before_lsr",
]


class Family(NamedTuple):
    """Who has which part in the grant, one value a person."""

    parent: np.ndarray
    stepparent: np.ndarray
    child: np.ndarray
    member: np.ndarray
    counted: np.ndarray


def family_of(person, period, as_entered=False):
    """The caretakers, the children, the group members and whose income counts.

    ``as_entered`` gives the family without the children whom only a reported role
    or parent ids let in. A parent whom no other child makes a parent is left out
    with them, and roles, members and incomes follow from the children who remain.
    """
    role = person("ia_fip_caretaker_role", period)
    r = role.possible_values
    child = person("ia_fip_is_child", period)
    related = person("is_related_to_head_or_spouse", period.this_year)
    # A reported application establishes the relationship in every count.
    separate = person.spm_unit.any(person("ia_fip_separate_applicant", period))
    related = related | separate
    if not as_entered or not np.any(child & ~related):
        return Family(
            role == r.PARENT,
            role == r.STEPPARENT,
            person("ia_fip_child_has_caretaker", period),
            person("ia_fip_group_member", period),
            person("ia_fip_income_included", period),
        )
    child = child & related
    reported = person("ia_fip_reported_caretaker_role", period)
    not_reported = reported == r.NOT_REPORTED
    parent, stepparent = parents_and_stepparents(person, period, child)
    parent = where(not_reported, parent, reported == r.PARENT)
    stepparent = where(not_reported, stepparent, reported == r.STEPPARENT)
    child = child & lives_with_caretaker(person, period, parent)
    not_on_ssi = ~person("ia_fip_excluded_for_ssi", period)
    eligible = person("ia_fip_immigration_status_eligible_person", period)
    # Without a child who can qualify the family, nobody is in the group.
    member = (
        (child | parent | (reported == r.INCLUDED_RELATIVE))
        & (eligible & person.spm_unit.any(child & eligible))
        & not_on_ssi
    )
    return Family(
        where(separate, role == r.PARENT, parent),
        where(separate, role == r.STEPPARENT, stepparent),
        where(separate, person("ia_fip_child_has_caretaker", period), child),
        where(separate, person("ia_fip_group_member", period), member),
        where(
            separate,
            person("ia_fip_income_included", period),
            member | (parent & not_on_ssi),
        ),
    )


def divert(earned, unearned, needs):
    """Take ``needs`` out of earned income first, then unearned income."""
    from_earned = min_(max_(earned, 0), needs)
    from_unearned = min_(max_(unearned, 0), needs - from_earned)
    return earned - from_earned, unearned - from_unearned


def less_share(amount, rate, as_entered=False):
    """What a percentage leaves of an amount. Only the usual count cuts it to cents."""
    return amount * (1 - rate) if as_entered else amount - share_of(amount, rate)


def nonexempt_income(person, period, p, as_entered=False, exemption=0):
    """Monthly gross earnings, earnings after the 20% deduction, unearned income.

    ``as_entered`` respects reported beneficiaries without further allocation and cuts
    nothing to cents. ``exemption`` is what comes off current child support.
    """
    gross = person("ia_fip_nonexempt_earned_income_person", period)
    if as_entered:
        earnings = person("tanf_gross_earned_income", period)
        for source in BUSINESS_SOURCES:
            earnings = earnings - min_(person(source, period), 0)
        # The earnings of a student who is exempt stay out.
        gross = where(gross > 0, earnings, 0).astype(np.float64)
        unearned = add(person, period, p.income.unearned)
    else:
        gross = drop_third_digit(gross)
        unearned = person("ia_fip_nonexempt_unearned_income_person", period)
        unearned = unearned - exempt_support(person, period, exemption)
    net = less_share(gross, p.income.earned_income_deduction, as_entered)
    return gross, net, unearned.astype(np.float64)


def cares_for_child(person, period):
    """Caretakers of the children at home, in the eligible group or outside it."""
    child = person("ia_fip_child_has_caretaker", period)
    role = person("ia_fip_caretaker_role", period)
    r = role.possible_values
    # Without any role at home, a relative who heads the child's tax unit cares
    # for the child. A stepparent beside the parent has a budget of their own.
    head = is_or_is_married_to(person, person("is_tax_unit_head", period.this_year))
    return where(
        person.spm_unit.any(role != r.NONE),
        (role != r.NONE)
        & ((role != r.STEPPARENT) | ~person.spm_unit.any(role == r.PARENT)),
        head & lives_with_another(person, child),
    )


def support_by_recipient(person, period):
    """Monthly child support by the person whose income it is.

    Support is income of the child it is for, whoever in the home gets it (manual
    4-E, pages 2, 48 and 92). What is entered on a caretaker outside the eligible
    group, such as a parent on SSI, goes to the children in the group. What is
    entered on anyone else stays with that person.
    """
    support = drop_third_digit(person("tanf_child_support_income", period))
    child = person("ia_fip_child_has_caretaker", period)
    grouped = person("ia_fip_group_member", period)
    in_grant = child & grouped
    moves = cares_for_child(person, period) & ~grouped & ~child
    # For a separate grant, report support on the child it belongs to.
    # Support for omitted siblings is not the SSI applicant's own income.
    separate = person.spm_unit.any(person("ia_fip_separate_applicant", period))
    applicant = person("ia_fip_separate_applicant", period)
    support = where(applicant & ~child & ~person.spm_unit.any(in_grant), 0, support)
    moves = moves & person.spm_unit.any(in_grant) & ~separate
    moved = person.spm_unit.sum(moves * support)
    return ~moves * support + in_grant * moved / max_(person.spm_unit.sum(in_grant), 1)


def support_may_be_for_others(spm_unit, period):
    """Homes where support entered on a caretaker may be for someone outside the grant.

    Support doesn't count if it is for a child at home who is outside the eligible
    group, or for a child who lives elsewhere and gets it (manual 4-E, page 48). The
    entry doesn't show which child it is for. What a caretaker outside the group gets
    is not the group's income unless it is for a child in the group. The model's one
    group can also hold two families, such as a relative's own child and the nieces
    the relative cares for (manual 4-C, page 56).

    If the parent ids let a half-sibling into the group, the same goes for every
    caretaker, because the grant as entered covers other people than the group.
    """
    person = spm_unit.members
    support = drop_third_digit(person("tanf_child_support_income", period))
    child = person("ia_fip_child_has_caretaker", period)
    grouped = person("ia_fip_group_member", period)
    caretaker = cares_for_child(person, period)
    receives = caretaker & ~child & (support > 0)
    outside = (
        ~grouped & (child | ~caretaker) & younger_at_home(person, period, receives)
    )
    # If a reported role or parent ids let in every child, the support counts.
    member = family_of(person, period, as_entered=True).member
    let_in = person.spm_unit.any(grouped & ~member)
    open_entry = outside | (receives & (~grouped | let_in))
    return spm_unit.any(open_entry) & has_related_child(spm_unit, period)


def has_related_child(spm_unit, period):
    """Homes with an eligible child whom the input calls related, also one on SSI."""
    person = spm_unit.members
    eligible = person("ia_fip_immigration_status_eligible_person", period)
    return spm_unit.any(family_of(person, period, as_entered=True).child & eligible)


def half_sibling_is_open(spm_unit, period, parameters):
    """Homes where a half-sibling whom the parent ids let in may not change the grant.

    ``keeps`` are homes that keep the grant as entered, without that half-sibling. The
    model has one grant for a home, so a half-sibling can bring in the income of a
    second family. A barred child can tie two families together in the same way. And a
    further child whose only tie is a parent let in here isn't in the group, although
    by rule 441-41.28(1)"a" that child belongs to it.

    ``may_choose`` are other homes where the family can choose who is in the group. The
    higher grant applies. In a married couple with children of each and none together,
    one can apply without the other, and a minor parent can apply without the parent
    they live with (rule 441-41.28(2)"b"(4) and (2), manual 4-C, pages 53 to 55, see
    ``can_apply_apart``). A child on SSI "is not considered a 'dependent child'", so
    that child's brothers, sisters and other parent can stay out (page 42).
    ``together`` are homes with a child on SSI, without such a couple or minor parent,
    where the half-sibling is also one of a related child who isn't on SSI. Then both
    children are in the group, or neither.

    Where the input calls every eligible child unrelated, the grant as entered is zero.
    Those homes keep it only for a further child, or if a parent would divert income to
    a barred child who isn't theirs.
    """
    person = spm_unit.members

    def is_parent_of(children):
        return sum_of_own_children(person, period, children) > 0

    here = person("ia_fip_child_has_caretaker", period)
    related = here & person("is_related_to_head_or_spouse", period.this_year)
    let_in = here & ~related
    child = of_child_age(person, period, parameters)
    on_ssi = child & person("ia_fip_excluded_for_ssi", period)
    status = person("ia_fip_immigration_status_eligible_person", period)
    barred = child & ~status & ~on_ssi
    further_child = (
        child
        & ~on_ssi
        & ~person("ia_fip_is_child", period)
        & names_parent(person, period, is_parent_of(let_in))
    )
    family = family_of(person, period)
    own_barred = sum_of_own_children(person, period, here & barred)
    diverts_to_others = (
        (family.parent & family.counted)
        & (own_barred > 0)
        & (own_barred < person.spm_unit.sum(here & barred))
    )
    has_related = has_related_child(spm_unit, period)
    keeps = spm_unit.any(let_in) & (
        spm_unit.any(further_child)
        | where(
            has_related,
            spm_unit.any(barred | in_another_family(person, period, child)),
            spm_unit.any(diverts_to_others),
        )
    )
    apart = spm_unit.any(can_apply_apart(person, period, child))
    has_choice = apart | spm_unit.any(on_ssi)
    may_choose = spm_unit.any(let_in) & has_related & ~keeps & has_choice
    # A parent who is there only for a child on SSI can stay out.
    can_stay_out = family.member & is_parent_of(on_ssi) & ~is_parent_of(here & ~on_ssi)
    tied = (
        let_in & ~on_ssi & names_parent(person, period, is_parent_of(related & ~on_ssi))
    )
    together = spm_unit.any(tied) & ~spm_unit.any(can_stay_out) & ~apart
    separate = spm_unit.any(person("ia_fip_separate_applicant", period))
    return keeps & ~separate, may_choose & ~separate, together


def grant_without_children(spm_unit, period, parameters):
    """The highest grant for the parents of a child on SSI without any other child.

    The parent "can be the only member of the eligible group if the only eligible child
    receives SSI", and that child's brothers and sisters can stay out (manual 4-C, page
    42). Child support is income of a child, so it doesn't count here.
    """
    person = spm_unit.members
    p = parameters(period).gov.states.ia.dhs.fip
    on_ssi = person("ia_fip_excluded_for_ssi", period)
    on_ssi = on_ssi & of_child_age(person, period, parameters)
    parent = person("ia_fip_group_member", period) & (
        sum_of_own_children(person, period, on_ssi) > 0
    )
    gross_earned, net_earned, unearned = nonexempt_income(person, period, p)
    unearned = unearned - support_by_recipient(person, period)
    earned_left, unearned_left = divert(
        net_earned, unearned, support_paid(person, period, ["child_support_expense"])
    )
    enrolled = spm_unit("is_tanf_enrolled", period)
    amounts = [parent, gross_earned + unearned, earned_left, unearned_left]

    def grant(people, gross, earned, unearned, enrolled):
        need, payment = [
            fip_standard(people, p.max_unit_size, schedule)
            for schedule in (p.need_standard, p.payment_standard)
        ]
        disregard = p.income.work_incentive_disregard
        countable = less_share(earned, disregard) + unearned
        passes = (
            within_limit(gross, need * p.income.gross_income_limit_percent)
            & (enrolled | is_below(earned + unearned, need))
            & is_below(countable, payment)
        )
        return passes * whole_dollar_grant(payment, countable, p.minimum_payment)

    couple = grant(*(spm_unit.sum(parent * amount) for amount in amounts), enrolled)
    alone = grant(*(parent * amount for amount in amounts), spm_unit.project(enrolled))
    return max_(couple, spm_unit.max(alone))


def second_parent_is_presumed(spm_unit, period):
    """Homes where only the tax unit roles make someone a parent, against other entries.

    Support usually comes from a parent who lives elsewhere, so in a home with
    support that person may be a stepparent, a partner or a grown child. So may
    someone who lives with a relative whose role is reported. The parent ids show it.
    """
    person = spm_unit.members
    role = person("ia_fip_caretaker_role", period)
    r = role.possible_values
    reported = person("ia_fip_reported_caretaker_role", period)
    child = person("ia_fip_child_has_caretaker", period)
    relative = (reported == r.INCLUDED_RELATIVE) | (reported == r.EXCLUDED_RELATIVE)
    presumed = (
        (role == r.PARENT)
        & (reported == r.NOT_REPORTED)
        & (sum_of_own_children(person, period, child) == 0)
    )
    support = add(
        person, period, ["tanf_child_support_income", "child_support_expense"]
    )
    return (
        spm_unit.any(presumed)
        & (spm_unit.sum(role != r.NONE) > 1)
        & ((spm_unit.sum(support) > 0) | spm_unit.any(relative))
    )


def exempt_support(person, period, exemption):
    """The exempt part of monthly child support, if all of it is current support.

    The first $50 a month is left out once for all the people whose income counts,
    shared by what they receive. Anyone else has it on their own support.
    """
    support = support_by_recipient(person, period)
    grouped = person("ia_fip_income_included", period)
    received = where(grouped, person.spm_unit.sum(grouped * support), support)
    share = support / where(received > 0, received, 1)
    return min_(received, exemption) * share


def support_paid(person, period, payments):
    """What a person pays each month to people outside the home.

    Under 441 IAC 41.27(4)(b), enter only ordered child support actually
    paid for a child living elsewhere, including arrears. Omit payments for
    children now home even when both parents live there. The expense does
    not identify the child. Each payment is cut to cents before adding.
    """
    return sum(max_(monthly_amount(person, source, period), 0) for source in payments)


def dependent_outside_grant(person, period, p, income, member):
    """Tax dependents outside the grant whose own income doesn't meet their needs."""
    alone, with_another = [
        fip_standard(np.full(person.count, people), p.max_unit_size, p.need_standard)
        for people in (1, 2)
    ]
    return (
        ~person("is_tax_unit_head_or_spouse", period.this_year)
        & ~member
        & ~person("ia_fip_excluded_for_ssi", period)
        & (income < with_another - alone)
    )


def deemed_stepparent(person, period, family):
    """A stepparent outside the grant who lives with the FIP parent."""
    return (
        family.stepparent
        & person.spm_unit.any(family.parent)
        & ~person("ia_fip_excluded_for_ssi", period)
    )


def stepparent_budget(person, period, p, family, as_entered=False, exemption=0):
    """What the needs of a stepparent's own unit leave of the stepparent's income.

    Child support and alimony paid to people outside the home come off first,
    as rule 441-41.27(8)"b"(4) says. The unit is the stepparent and the tax
    dependents outside the grant whose parent ids name the stepparent, and its
    needs follow the standard of need. A dependent's own income meets only that
    dependent's needs.

    Returns earned income (net of the 20% deduction and before the 58% work
    disregard), unearned income, and the needs of children shared with the FIP
    parent that the stepparent's income doesn't meet. Other people have zero.
    """
    stepparent = deemed_stepparent(person, period, family)
    gross_earned, net_earned, gross_unearned = nonexempt_income(
        person, period, p, as_entered, exemption
    )
    income = gross_earned + gross_unearned

    def unit_needs(dependent):
        people = 1 + sum_of_own_children(person, period, dependent)
        own_income = sum_of_own_children(person, period, dependent * income)
        return fip_standard(people, p.max_unit_size, p.need_standard) - own_income

    dependent = dependent_outside_grant(person, period, p, income, family.member)
    shared = names_parent(person, period, family.parent)
    needs = unit_needs(dependent)
    shared_needs = needs - unit_needs(dependent & ~shared)

    payments = ["child_support_expense", "alimony_expense"]
    paid = 0 if as_entered else support_paid(person, period, payments)
    earned, unearned = divert(
        stepparent * net_earned, stepparent * gross_unearned, paid
    )
    unmet_needs = max_(needs - earned - unearned, 0)
    return (
        *divert(earned, unearned, needs),
        stepparent * min_(unmet_needs, max_(shared_needs, 0)),
    )


def companion_budget(person, period, p, schedule, disregard, barred_child, exemption):
    """What a parent's unmarried companion can give the barred children they share.

    Rule 441-41.27(4)"a" and manual 4-E, pages 82-88. The parent can divert income
    to those children only if the companion and the children together pass all
    three income tests. The companion's income then meets the needs of the
    companion, of the companion's other dependents, and last of those children.

    Support entered on the companion may be for a child of the companion's own, whose
    income meets only that child's needs, or for a child who lives elsewhere and gets
    it (manual 4-E, pages 48 and 83). The count with an exemption leaves it all out.

    Returns the companions who fail a test, and the income left for the children.
    """
    family = family_of(person, period)
    children = sum_of_own_children(person, period, barred_child)
    companion = (
        (children > 0)
        & ~family.parent
        & ~deemed_stepparent(person, period, family)
        & ~person("ia_fip_excluded_for_ssi", period)
    )
    gross_earned, net_earned, gross_unearned = nonexempt_income(
        person, period, p, exemption=exemption
    )
    if exemption:
        support = support_by_recipient(person, period)
        support = support - exempt_support(person, period, exemption)
        gross_unearned = gross_unearned - companion * support
    income = gross_earned + gross_unearned
    children_income = sum_of_own_children(person, period, barred_child * income)
    other = dependent_outside_grant(person, period, p, income, family.member)
    other = other & ~barred_child
    # Manual 4-E p. 83. For each companion, find the unmet increment for
    # each possible number of dependents. For a given number it is greatest
    # for those with the least income. Keeping the largest shortfall ensures
    # that adding a child can never pay down another child's unmet need.
    parents = np.concatenate(own_parents(person, period))
    dependents = np.tile(np.arange(person.count), 2)
    linked = (parents >= 0) & companion[parents] & other[dependents]
    owners = parents[linked]
    amounts = income[dependents[linked]]
    order = np.lexsort((amounts, owners))
    owners = owners[order]
    _, starts, groups = np.unique(owners, return_index=True, return_inverse=True)
    first = starts[groups]
    number = np.arange(owners.size) - first + 1
    # Sum whole cents so an earlier family cannot affect rounding.
    cents = np.r_[0, np.cumsum(np.rint(amounts[order] * 100).astype(np.int64))]
    own_income = (cents[1:] - cents[first]) / 100
    earned, unearned = divert(
        net_earned,
        gross_unearned,
        support_paid(person, period, ["child_support_expense"]),
    )

    def others_needs(people, schedule):
        """What the other dependents need on top of a unit of this many people."""
        needs = np.zeros(person.count)
        if owners.size:
            base = people[owners]
            increment = fip_standard(
                base + number, p.max_unit_size, schedule
            ) - fip_standard(base, p.max_unit_size, schedule)
            np.maximum.at(needs, owners, increment - own_income)
        return needs

    def left_after(needs, disregard):
        earned_left, unearned_left = divert(earned, unearned, needs)
        return earned_left - share_of(earned_left, disregard) + unearned_left

    def passes(schedule, disregard):
        left = left_after(others_needs(1 + children, schedule), disregard)
        limit = fip_standard(1 + children, p.max_unit_size, schedule)
        return is_below(left + children_income, limit)

    # The resource test already counts what the companion and the children own.
    gross_limit = p.income.gross_income_limit_percent * fip_standard(
        1 + children, p.max_unit_size, p.need_standard
    )
    within_limits = (
        (income + children_income - gross_limit <= storage_error(gross_limit))
        & passes(p.need_standard, 0)
        & passes(p.payment_standard, p.income.work_incentive_disregard)
    )
    one = np.ones(person.count)
    own_needs = fip_standard(one, p.max_unit_size, schedule)
    left = left_after(own_needs + others_needs(one, schedule), disregard)
    return companion & ~within_limits, companion * within_limits * left


def budget_income(spm_unit, period, p, schedule, disregard=0):
    """Earned and unearned income left for the unit after every diversion.

    Earned income is net of the 20% deduction and the 58% work disregard.
    ``schedule`` is the standard of need for the applicant net test and the
    payment standard for the grant. ``disregard`` is the work disregard of the
    same test.
    """
    count = [spm_unit, period, p, schedule, disregard]
    return choose_count(
        spm_unit,
        period,
        entered=income_left(*count, True),
        past_due=income_left(*count, False),
        current=income_left(*count, False, p.income.child_support_exemption),
    )


def choose_count(spm_unit, period, entered, past_due, current):
    """Income in the count of support that ``ia_fip_support_count`` picks.

    Every income test and the grant use the same count. Each count is a list of
    parts, such as earned and unearned income.
    """
    count = spm_unit("ia_fip_support_count", period)
    c = count.possible_values
    return [
        select(
            [count == c.AS_ENTERED, count == c.CURRENT], [as_is, exempt], default=whole
        )
        for as_is, exempt, whole in zip(entered, current, past_due)
    ]


class IndependentBudgets(NamedTuple):
    parent: np.ndarray
    need: np.ndarray
    payment: np.ndarray
    resources: np.ndarray
    income: np.ndarray
    grant: np.ndarray

    def total(self, spm_unit, amounts, usual):
        return where(
            spm_unit.any(self.parent), spm_unit.sum(self.parent * amounts), usual
        )

    def passes(self, spm_unit, test, usual):
        return where(spm_unit.any(self.parent), spm_unit.any(self.parent & test), usual)


def independent_budgets(spm_unit, period, p):
    """Budget each unmarried parent's family on that parent's row (4-C, p. 53)."""
    parent = independent_parents(spm_unit, period)
    if parent is None:
        return None
    person = spm_unit.members
    child = person("ia_fip_child_has_caretaker", period)

    def family(values):
        return values + sum_of_own_children(person, period, child * values)

    size = 1 + sum_of_own_children(person, period, child)
    need = fip_standard(size, p.max_unit_size, p.need_standard)
    payment = fip_standard(size, p.max_unit_size, p.payment_standard)
    enrolled = person.spm_unit("is_tanf_enrolled", period)
    current_recipient = person("ia_fip_is_recipient", period)
    # Without a named recipient, enrollment applies to each separate family.
    has_recipient = spm_unit.project(spm_unit.any(current_recipient))
    family_continuing = enrolled & (~has_recipient | (family(current_recipient) > 0))
    gross, earned, unearned = nonexempt_income(person, period, p)
    gross_test = within_limit(
        family(gross + unearned), need * p.income.gross_income_limit_percent
    )
    paid = support_paid(person, period, ["child_support_expense"])
    earned, unearned = divert(earned, unearned, paid)
    net = family(earned + unearned)
    countable = less_share(family(earned), p.income.work_incentive_disregard) + family(
        unearned
    )
    income = (
        gross_test
        & (family_continuing | is_below(net, need))
        & is_below(countable, payment)
    )

    # A recipient in the other family cannot raise this family's limit.
    recipient = current_recipient
    months = max_(person.spm_unit("ia_fip_months_since_application", period), 0)
    for offset in np.unique(months):
        prior = person("ia_fip_is_recipient", period.offset(-1 - int(offset)))
        recipient = recipient | ((months == offset) & prior)
    limit = where(
        family_continuing | (family(recipient) > 0),
        p.resources.recipient_limit,
        p.resources.applicant_limit,
    )
    cash = add(
        person, period.this_year, ["bank_account_assets", "stock_assets", "bond_assets"]
    )
    equity = person("ia_fip_available_real_estate_equity", period)
    exempt = person("ia_fip_exempt_real_estate_equity", period)
    assets = max_(family(cash), 0) + family(max_(equity - max_(exempt, 0), 0))
    resources = np.round(assets, 2) <= limit
    grant = whole_dollar_grant(payment, countable, p.minimum_payment)
    return IndependentBudgets(
        parent, need, payment, resources, income, grant * income * resources
    )


def grant_in_count(spm_unit, period, p, as_entered, exemption=0):
    """The grant that one count of support gives, and its countable income.

    The same count goes through all three income tests and the minimum grant.
    """
    home, count = [spm_unit, period, p], [as_entered, exemption]
    disregard = p.income.work_incentive_disregard
    need = spm_unit("ia_fip_standard_of_need", period).astype(np.float64)
    payment = spm_unit("ia_fip_payment_standard", period)
    net = sum(income_left(*home, p.need_standard, 0, *count))
    countable = sum(income_left(*home, p.payment_standard, disregard, *count))
    passes = (
        within_limit(
            gross_income(*home, *count), need * p.income.gross_income_limit_percent
        )
        & (spm_unit("is_tanf_enrolled", period) | is_below(net, need))
        & is_below(countable, payment)
    )
    grant = whole_dollar_grant(payment, countable, p.minimum_payment)
    return passes * grant, countable


def group_size(spm_unit, period, family):
    """How many people of the eligible group are members in this family."""
    grouped = spm_unit.members("ia_fip_group_member", period)
    left_out = spm_unit.sum(grouped) - spm_unit.sum(family.member)
    return spm_unit("ia_fip_eligible_group_size", period) - left_out


def others_add(spm_unit, period, p, schedule, family):
    """What the group members who aren't in this family add to a standard."""
    with_them, without = [
        fip_standard(people, p.max_unit_size, schedule)
        for people in (
            spm_unit("ia_fip_eligible_group_size", period),
            group_size(spm_unit, period, family),
        )
    ]
    return with_them - without


def gross_income(spm_unit, period, p, as_entered, exemption=0):
    """Gross income for the 185% test, in one of the three counts of support."""
    person = spm_unit.members
    family = family_of(person, period, as_entered)
    count = [as_entered, exemption]
    earned, _, unearned = nonexempt_income(person, period, p, *count)
    # A stepparent's income counts after the stepparent's own deductions, which
    # include the work disregard only once the family receives FIP.
    step_earned, step_unearned, _ = stepparent_budget(person, period, p, family, *count)
    enrolled = spm_unit("is_tanf_enrolled", period)
    disregard = p.income.work_incentive_disregard * enrolled
    total = spm_unit.sum(
        family.counted * (earned + unearned) + step_unearned
    ) + less_share(spm_unit.sum(step_earned), disregard, as_entered)
    if as_entered:
        rate = p.income.gross_income_limit_percent
        total = total + rate * others_add(spm_unit, period, p, p.need_standard, family)
    return total


def income_left(spm_unit, period, p, schedule, disregard, as_entered, exemption=0):
    """Income for ``budget_income`` in one of the counts of support.

    The count of support as entered is for homes where the entries don't show whose
    it is, or whether it is past due. It leaves out the exemption, the support paid,
    the companion's income, and the children whom only a reported role or parent ids
    let in, with the parents they bring. Their part of the standard counts as income.
    """
    person = spm_unit.members
    family = family_of(person, period, as_entered)
    parent, child, counted = family.parent, family.child, family.counted
    barred = ~person("ia_fip_immigration_status_eligible_person", period) & ~person(
        "ia_fip_excluded_for_ssi", period
    )
    size = group_size(spm_unit, period, family)

    def added_need(people):
        """What the schedule adds when this many people join the eligible group."""
        return fip_standard(size + people, p.max_unit_size, schedule) - fip_standard(
            size, p.max_unit_size, schedule
        )

    # A parent whom immigration status keeps out retains their own added need.
    one_more = person.spm_unit.project(added_need(1))
    gross_earned, net_earned, gross_unearned = nonexempt_income(
        person, period, p, as_entered, exemption
    )
    if as_entered:
        support = paid = np.zeros(person.count)
    else:
        # Support entered on a parent or relative is income of the child it is for
        # (manual 4-E, page 48). What is entered on a child is that child's own.
        support = (counted & ~child) * (
            support_by_recipient(person, period)
            - exempt_support(person, period, exemption)
        )
        # Court-ordered child support that is paid comes off (441-41.27(4)"b").
        paid = support_paid(person, period, ["child_support_expense"])
    # The needs of others come only off the parent's own earnings and other income.
    earned, unearned = divert(
        counted * net_earned,
        counted * gross_unearned - support,
        paid + parent * barred * one_more,
    )

    # Parents then divert income to the unmet needs of their own barred children.
    # A child's income meets only that child's needs. A child shared with a
    # stepparent belongs to the stepparent's unit, whose income comes first.
    # An unmarried companion who shares the barred child is found by parent ids.
    step_earned, step_unearned, step_unmet = stepparent_budget(
        person, period, p, family, as_entered, exemption
    )
    barred_child = child & barred
    child_income = gross_earned + gross_unearned
    if as_entered:
        fails, companion_left = np.zeros((2, person.count), dtype=bool)
    else:
        fails, companion_left = companion_budget(
            person, period, p, schedule, disregard, barred_child, exemption
        )
    needy_child = (
        barred_child
        & ~names_parent(
            person, period, deemed_stepparent(person, period, family) | fails
        )
        & (child_income < one_more)
    )

    def needs_of(children):
        added = added_need(spm_unit.sum(children))
        return max_(added - spm_unit.sum(children * child_income), 0)

    shared_child = needy_child & names_parent(person, period, companion_left > 0)
    met_by_companion = min_(spm_unit.sum(companion_left), needs_of(shared_child))
    unmet_needs = needs_of(needy_child) - met_by_companion + spm_unit.sum(step_unmet)
    unlinked = ~has_parent_ids(person, period.this_year)
    diverts = parent & (
        (sum_of_own_children(person, period, barred_child) > 0)
        | person.spm_unit.any(barred_child & unlinked)
    )
    parent_earned, parent_unearned = divert(
        spm_unit.sum(diverts * earned), spm_unit.sum(diverts * unearned), unmet_needs
    )
    earned_left = spm_unit.sum(~diverts * earned + step_earned) + parent_earned
    unearned_left = (
        spm_unit.sum(~diverts * unearned + support + step_unearned) + parent_unearned
    )
    earned_left = less_share(earned_left, disregard, as_entered)
    if as_entered:
        added = others_add(spm_unit, period, p, schedule, family)
        # A loss leaves the whole standard of the family as entered, and no more.
        loss = min_(earned_left + unearned_left, 0)
        unearned_left = unearned_left + added - where(added > 0, loss, 0)
    return earned_left, unearned_left
