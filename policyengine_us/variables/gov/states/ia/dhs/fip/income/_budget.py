from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._family import (
    is_or_is_married_to,
    lives_with_another,
    names_parent,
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
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


BUSINESS_SOURCES = [
    "self_employment_income_before_lsr",
    "sstb_self_employment_income_before_lsr",
]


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

    ``as_entered`` leaves support whole with the person it is entered on, and cuts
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
    support = monthly_amount(person, "child_support_received", period)
    child = person("ia_fip_child_has_caretaker", period)
    grouped = person("ia_fip_group_member", period)
    in_grant = child & grouped
    moves = cares_for_child(person, period) & ~grouped & ~child
    moves = moves & person.spm_unit.any(in_grant)
    moved = person.spm_unit.sum(moves * support)
    return ~moves * support + in_grant * moved / max_(person.spm_unit.sum(in_grant), 1)


def may_hold_two_families(spm_unit, period, in_grant, recipient):
    """Whether some, but not all, children in the group may be an outside caretaker's.

    Parent ids show whose child each one is. A child without them may be the
    recipient's own if another child isn't. That is a child whose ids name someone
    else, or the child for whom a relative, or a second parent at home, has the role.
    Two outside caretakers who get support, each for children of their own, are two
    families too. A married couple may apply as one, but the entries don't show it.
    """
    person = spm_unit.members
    role = person("ia_fip_caretaker_role", period)
    r = role.possible_values
    parent = role == r.PARENT
    relative = (role == r.INCLUDED_RELATIVE) | (role == r.EXCLUDED_RELATIVE)
    theirs = in_grant & names_parent(person, period, recipient)
    no_ids = in_grant & ~has_parent_ids(person, period.this_year)
    others = spm_unit.any(in_grant & ~theirs & ~no_ids)
    role_for_another = (spm_unit.sum(in_grant) > 1) & (
        spm_unit.any((recipient & ~parent) | relative) | (spm_unit.sum(parent) > 1)
    )
    own = recipient * sum_of_own_children(person, period, in_grant)
    each_their_own = (spm_unit.sum(own > 0) > 1) & (
        spm_unit.sum(own) == spm_unit.sum(in_grant)
    )
    return spm_unit.any(recipient) & (
        (spm_unit.any(theirs | no_ids) & others)
        | (spm_unit.any(no_ids) & (spm_unit.any(theirs) | role_for_another))
        | each_their_own
    )


def support_may_be_for_others(spm_unit, period):
    """Homes where support entered on a caretaker may be for someone outside the grant.

    Support for a child at home who is outside the eligible group doesn't count
    (manual 4-E, page 48), and the entry doesn't show which child it is for. The
    model's one group can also hold two families, such as a relative's own child and
    the nieces the relative cares for. Those are separate groups (manual 4-C, page 56).
    """
    person = spm_unit.members
    support = monthly_amount(person, "child_support_received", period)
    child = person("ia_fip_child_has_caretaker", period)
    grouped = person("ia_fip_group_member", period)
    caretaker = cares_for_child(person, period)
    receives = caretaker & ~child & (support > 0)
    outside = (
        ~grouped & (child | ~caretaker) & younger_at_home(person, period, receives)
    )
    # If a reported role or parent ids let in every child, the support counts.
    in_grant = child & grouped & ~child_called_unrelated(person, period)
    two = may_hold_two_families(spm_unit, period, in_grant, receives & ~grouped)
    return (spm_unit.any(outside) | two) & spm_unit.any(in_grant)


def second_parent_is_presumed(spm_unit, period):
    """Homes with support where only the tax unit roles make someone a parent.

    A child whose parents both live at home gets no support, so that person may be
    a stepparent, a partner or a grown child. The parent ids show it.
    """
    person = spm_unit.members
    role = person("ia_fip_caretaker_role", period)
    r = role.possible_values
    reported = person("ia_fip_reported_caretaker_role", period)
    child = person("ia_fip_child_has_caretaker", period)
    presumed = (
        (role == r.PARENT)
        & (reported == reported.possible_values.NOT_REPORTED)
        & (sum_of_own_children(person, period, child) == 0)
    )
    support = add(person, period, ["child_support_received", "child_support_expense"])
    return (
        spm_unit.any(presumed)
        & (spm_unit.sum(role != r.NONE) > 1)
        & (spm_unit.sum(support) > 0)
    )


def child_called_unrelated(person, period):
    """Children whom only a reported role or parent ids let into the group."""
    related = person("is_related_to_head_or_spouse", period.this_year)
    return person("ia_fip_child_has_caretaker", period) & ~related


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

    Each payment is cut to cents before they are added.
    """
    return sum(max_(monthly_amount(person, source, period), 0) for source in payments)


def dependent_outside_grant(person, period, p, income):
    """Tax dependents outside the grant whose own income doesn't meet their needs."""
    alone, with_another = [
        fip_standard(np.full(person.count, people), p.max_unit_size, p.need_standard)
        for people in (1, 2)
    ]
    return (
        ~person("is_tax_unit_head_or_spouse", period.this_year)
        & ~person("ia_fip_group_member", period)
        & ~person("ia_fip_excluded_for_ssi", period)
        & (income < with_another - alone)
    )


def deemed_stepparent(person, period):
    """A stepparent outside the grant who lives with the FIP parent."""
    role = person("ia_fip_caretaker_role", period)
    r = role.possible_values
    return (
        (role == r.STEPPARENT)
        & person.spm_unit.any(role == r.PARENT)
        & ~person("ia_fip_excluded_for_ssi", period)
    )


def stepparent_budget(person, period, p, as_entered=False, exemption=0):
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
    stepparent = deemed_stepparent(person, period)
    role = person("ia_fip_caretaker_role", period)
    gross_earned, net_earned, gross_unearned = nonexempt_income(
        person, period, p, as_entered, exemption
    )
    income = gross_earned + gross_unearned

    def unit_needs(dependent):
        people = 1 + sum_of_own_children(person, period, dependent)
        own_income = sum_of_own_children(person, period, dependent * income)
        return fip_standard(people, p.max_unit_size, p.need_standard) - own_income

    dependent = dependent_outside_grant(person, period, p, income)
    shared = names_parent(person, period, role == role.possible_values.PARENT)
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

    Returns the companions who fail a test, and the income left for the children.
    """
    role = person("ia_fip_caretaker_role", period)
    children = sum_of_own_children(person, period, barred_child)
    companion = (
        (children > 0)
        & (role != role.possible_values.PARENT)
        & ~deemed_stepparent(person, period)
        & ~person("ia_fip_excluded_for_ssi", period)
    )
    gross_earned, net_earned, gross_unearned = nonexempt_income(
        person, period, p, exemption=exemption
    )
    income = gross_earned + gross_unearned
    children_income = sum_of_own_children(person, period, barred_child * income)
    other = dependent_outside_grant(person, period, p, income) & ~barred_child
    others = sum_of_own_children(person, period, other)
    others_income = sum_of_own_children(person, period, other * income)
    earned, unearned = divert(
        net_earned,
        gross_unearned,
        support_paid(person, period, ["child_support_expense"]),
    )

    def others_needs(people, schedule):
        """What the other dependents need on top of a unit of this many people."""
        with_others, without = [
            fip_standard(size, p.max_unit_size, schedule)
            for size in (people + others, people)
        ]
        return max_(with_others - without - others_income, 0)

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
    """Which count of income applies, when the entries don't tell support apart.

    The $50 exemption is for current support and not for past-due support (manual
    4-E, page 38), and one entry holds both. If the count of support as entered lies
    between the two lawful counts, it stays. If not, the nearer lawful count applies.
    Without the children whom only a role or parent ids let in, some homes have no
    child in the grant. There all of the support counts. Each count is a list of
    parts, such as earned and unearned income.
    """
    person = spm_unit.members
    in_grant = person("ia_fip_child_has_caretaker", period) & person(
        "ia_fip_group_member", period
    )
    has_child = spm_unit.any(in_grant & ~child_called_unrelated(person, period))
    low, high = sum(current), sum(past_due)
    held = where(has_child, sum(entered), np.inf)
    as_entered = spm_unit("ia_fip_support_counts_as_entered", period)
    stays = as_entered | ((held > low) & (held < high))
    return [
        select([stays, held <= low], [as_is, exempt], default=whole)
        for as_is, exempt, whole in zip(entered, current, past_due)
    ]


def children_let_in_add(spm_unit, period, p, schedule):
    """What the children whom only a role or parent ids let in add to a standard."""
    let_in = child_called_unrelated(spm_unit.members, period)
    size = spm_unit("ia_fip_eligible_group_size", period)
    let_in = spm_unit.sum(let_in & spm_unit.members("ia_fip_group_member", period))
    with_them, without = [
        fip_standard(people, p.max_unit_size, schedule)
        for people in (size, size - let_in)
    ]
    return with_them - without


def gross_income(spm_unit, period, p, as_entered, exemption=0):
    """Gross income for the 185% test, in one of the three counts of support."""
    person = spm_unit.members
    counted = person("ia_fip_income_included", period)
    if as_entered:
        counted = counted & ~child_called_unrelated(person, period)
    count = [person, period, p, as_entered, exemption]
    earned, _, unearned = nonexempt_income(*count)
    # A stepparent's income counts after the stepparent's own deductions, which
    # include the work disregard only once the family receives FIP.
    step_earned, step_unearned, _ = stepparent_budget(*count)
    enrolled = spm_unit("is_tanf_enrolled", period)
    disregard = p.income.work_incentive_disregard * enrolled
    total = spm_unit.sum(counted * (earned + unearned) + step_unearned) + less_share(
        spm_unit.sum(step_earned), disregard, as_entered
    )
    if as_entered:
        rate = p.income.gross_income_limit_percent
        total = total + rate * children_let_in_add(spm_unit, period, p, p.need_standard)
    return total


def income_left(spm_unit, period, p, schedule, disregard, as_entered, exemption=0):
    """Income for ``budget_income`` in one of the counts of support.

    The count of support as entered is for homes where the entries don't show whose
    it is, or whether it is past due. It leaves out the exemption, the support paid,
    the companion's income and the children whom only a reported role or parent ids
    let in. Their part of the standard then counts as income.
    """
    person = spm_unit.members
    role = person("ia_fip_caretaker_role", period)
    parent = role == role.possible_values.PARENT
    barred = ~person("ia_fip_immigration_status_eligible_person", period) & ~person(
        "ia_fip_excluded_for_ssi", period
    )
    size = spm_unit("ia_fip_eligible_group_size", period)
    counted = person("ia_fip_income_included", period)
    child = person("ia_fip_child_has_caretaker", period)
    if as_entered:
        let_in = child_called_unrelated(person, period)
        size = size - spm_unit.sum(let_in & person("ia_fip_group_member", period))
        counted, child = counted & ~let_in, child & ~let_in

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
        person, period, p, as_entered, exemption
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
        & ~names_parent(person, period, deemed_stepparent(person, period) | fails)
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
    if as_entered:
        let_in_add = children_let_in_add(spm_unit, period, p, schedule)
        unearned_left = unearned_left + let_in_add
    return less_share(earned_left, disregard, as_entered), unearned_left
