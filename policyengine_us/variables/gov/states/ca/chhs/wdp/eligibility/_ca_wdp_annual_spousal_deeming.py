"""The yearly income budget of California's 250% Working Disabled Program."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_child_allocation_scope import (
    _allocation_parent_rows,
    ssi_parental_child_allocation_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse.ssi_spousal_deeming_child_allocations import (
    ssi_spousal_child_allocation_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_child_allocation_monthly import (
    ssi_child_allocation,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_is_married,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    _ssi_parental_deeming_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    unlinked_parent,
)


def _in_cents(person, period, variables):
    """Add stored yearly amounts in 64-bit, each rounded to the cent."""
    return sum(
        np.round(np.asarray(add(person, period, [variable]), dtype=np.float64), 2)
        for variable in variables
    )


def _support_adjustment(person, period):
    # WDP assigns support itself. Restore the original payee before doing so.
    return person("child_support_received", period).astype(np.float64) - person(
        "ssi_child_support_income", period
    )


def _yearly_total(person, period, total, parts):
    """Return the sum of the parts, or the total itself where it was entered.

    Amounts are stored in 32-bit, so a stored total of several can miss a cent.
    """
    stored = _in_cents(person, period, [total])
    if total == "ssi_unearned_income":
        stored += np.round(_support_adjustment(person, period), 2)
    return where(np.abs(parts - stored) < 0.05, parts, stored)


def _after_support(person, period, unearned, earned):
    """Take the support that each person pays off their yearly income.

    20 CFR 416.1161(a)(10) leaves "Income used to comply with the terms of
    court-ordered support" out for an ineligible spouse and for a parent. It
    comes off unearned income first, as in SSI's step for a spouse.
    """
    support = max_(
        0, _in_cents(person, period, ["child_support_expense", "alimony_expense"])
    )
    unearned = max_(0, unearned)
    return (
        max_(0, unearned - support),
        max_(0, max_(0, earned) - max_(0, support - unearned)),
    )


def _dependent_or_at_home(person, period):
    """A separate tax return does not preclude living with a parent."""
    first, second = co_resident_parent_indices(person, period)
    return person("is_tax_unit_dependent", period) | (first >= 0) | (second >= 0)


def _is_unmarried_child(person, period, parameters):
    """Whether letter 00-16, section VI.B, defines a person as a child.

    "A child must be unmarried and not the head of a household and either (i)
    under age 18 or (ii) under age 22 and a student".
    """
    p = parameters(period).gov.ssa.ssi.eligibility.child
    is_student = (
        person("is_full_time_student", period)
        & (person("age", period) < p.deeming_student_age_limit)
        & _dependent_or_at_home(person, period)
    )
    return (
        (person("is_child", period) | is_student)
        & ~_ssi_is_married(person, period)
        & ~person("is_household_head", period)
    )


def _total_on_spouses_other_return(person, period, values):
    """Add up the values of the spouse's tax unit, if it isn't this one.

    Everyone in the tax unit gets the total.
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    files_apart = (spouse >= 0) & (tax_unit[safe_spouse] != tax_unit)
    total = person.tax_unit.sum(values)
    return person.tax_unit.max(where(files_apart, total[safe_spouse], 0))


def _support_for_children(person, period, is_child):
    """Return the child support that adults get for the children at home.

    It is unearned income "to the child", not to the adult who receives it
    (POMS SI 00830.420 B.1).
    """
    linked = linked_child_count(person, period, is_child) > 0
    has_child = (
        person.tax_unit.any(is_child)
        | (_total_on_spouses_other_return(person, period, is_child) > 0)
        | linked
    )
    support = max_(0, _in_cents(person, period, ["child_support_received"]))
    # A student can be both a child on MC 338 B and a parent. Do not
    # count the student or a sibling on a parent's return as their child.
    own_return = person("is_tax_unit_head", period) & (
        person.tax_unit.sum(is_child) > 1
    )
    student_parent = is_child & ~person("is_child", period) & (own_return | linked)
    return where((has_child & ~is_child) | student_parent, support, 0)


def _support_at_home(person, period, is_child):
    """Return the child support that all adults at home get.

    An adult who has no child on the own return can get it for a child on
    another one.
    """
    support = max_(0, _in_cents(person, period, ["child_support_received"]))
    return person.household.sum(where(is_child, 0, support))


def _grown_people_who_may_be_own_children(person, period, is_child):
    """Count the grown people at home who could be each couple's children.

    They have no parent ids and are younger than the older of the two spouses.
    own_children_in_household has no age limit, so it can count them too.
    """
    spouse = _ssi_spouse_index(person, period)
    age = person("age", period)
    couples_age = max_(age, where(spouse >= 0, age[np.maximum(spouse, 0)], 0))
    is_grown = ~is_child & ~has_parent_ids(person, period)
    own_index = np.arange(person.count)
    number = np.zeros(person.count)
    for member in household_member_indices(person):
        safe = np.maximum(member, 0)
        number += (
            (member >= 0)
            & (member != own_index)
            & (member != spouse)
            & is_grown[safe]
            & (age[safe] < couples_age)
        )
    return number


def _numbers_of_own_children(person, period, is_child):
    """Return the fewest and the most own children among those without ids.

    Without parent ids, own_children_in_household can say that not every child
    of the tax unit is the couple's. It doesn't say which one isn't, whether
    two adults count the same children, or whether it counts a grown person at
    home. If no count is entered, all are theirs.

    The number is infinite for a child whom the count doesn't leave open.
    """
    without_ids = is_child & ~has_parent_ids(person, period)
    children = person.tax_unit.sum(without_ids)
    counted = max_(
        0,
        person("own_children_in_household", period)
        - linked_child_count(person, period),
    )
    grown = _grown_people_who_may_be_own_children(person, period, is_child)
    minors = max_(0, counted - grown)
    # A spouse can file separately, and children can be on both returns.
    spouse = _ssi_spouse_index(person, period)
    spouses_minors = where(spouse >= 0, minors[np.maximum(spouse, 0)], 0)
    fewest = max_(
        0,
        person.tax_unit.max(max_(minors, spouses_minors))
        - _total_on_spouses_other_return(person, period, without_ids),
    )
    most = max_(
        person.tax_unit.sum(counted),
        person.tax_unit.max(_ssi_couple_total(person, period, counted)),
    )
    return [
        where(without_ids & (most > 0) & (number < children), number, np.inf)
        for number in (fewest, most)
    ]


def _child_allocations(
    person,
    month,
    parameters,
    is_applicant,
    own_children,
    best_reading,
    allocation_base=None,
):
    """Return the month's allocation for each child who isn't an applicant.

    MC 338, section II: "DO NOT include children on SSI/SSP or children
    eligible for the 250 Percent Program." SSI's own step also leaves out a
    disabled child who gets no SSI.

    If the count of own children doesn't cover every child, at best the couple's
    are those with the largest allocations, and at worst those with the smallest.
    """
    year = month.this_year
    is_ineligible = person("is_ssi_ineligible_child", month)
    is_disabled = _ssi_parental_deeming_child(person, year) & person(
        "is_ssi_aged_blind_disabled", year
    )
    if year.start.year >= FIRST_MODELED_YEAR and is_disabled.any():
        is_ineligible = is_ineligible | (is_disabled & ~_receives_ssi_ssp(person, year))
    allocations = ssi_child_allocation(
        person,
        month,
        parameters,
        is_ineligible & ~is_applicant,
        base_amount=allocation_base,
    )
    is_open = np.isfinite(own_children)
    if not is_open.any():
        return allocations
    # Everybody else has rank -1 and keeps their allocation.
    rank = person.get_rank(
        person.tax_unit,
        -allocations if best_reading else allocations,
        condition=is_open,
    )
    return where(rank < own_children, allocations, 0)


def _receives_ssi_ssp(person, period):
    return add(person, period, ["ssi", "ca_state_supplement_person"]) > 0


def _less_support(
    person,
    month,
    allocations,
    total,
    support,
    is_child,
    best_reading,
):
    """Take the support that the children get off the sum of their allocations.

    MC 338, section II, lines 3 and 4. The entry of an adult who receives it
    doesn't say for which child. It can be any child at home, whichever tax
    return the child is on. At best it is for the other child with the smallest
    allocation, or for one whose allocation isn't in the sum. At worst it lowers
    the allocations of all, also if somebody else at home receives it.
    """
    limit = total
    if best_reading:
        home = person.household
        has_none = is_child & (allocations <= 0)
        smallest = home.min(where(allocations > 0, allocations, np.inf))
        can_be_for_another = (home.sum(has_none) - has_none > 0) | (
            home.sum(allocations) > total + 0.01
        )
        limit = where(can_be_for_another, 0, min_(total, smallest))
    return total - min_(support, limit)


def _work_expenses(person, period, name, *entries):
    """Return each month's entered work expenses at an annual rate.

    A purchase can count for the 11 months after its own (20 CFR 416.976(e)).
    Without any entry the amount is zero, and the months needn't be calculated.
    """
    months = [period.first_month.offset(number) for number in range(-11, 12)]
    is_entered = any(
        has_input_for_period(person.simulation, entry, month)
        for entry in (name, *entries)
        for month in months
    )
    if not is_entered:
        return [np.zeros(person.count)] * MONTHS_IN_YEAR
    return [
        max_(0, _in_cents(person, month, [name])) * MONTHS_IN_YEAR
        for month in period.get_subperiods(MONTH)
    ]


def _ineligible_spouse_income(
    person,
    period,
    month,
    unearned,
    earned,
    support,
    is_child,
    each,
    best_reading,
):
    """Return the spouse's remaining monthly income at an annual rate.

    These are SSI's steps (20 CFR 416.1163(a) and (b)): after the support, the
    student exclusion and the ineligible children's allocations come off,
    unearned income first. SSI's own deemed amounts are zero for a worker it
    doesn't find disabled, so the steps are repeated here.
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    unearned_left = where(spouse >= 0, unearned[safe_spouse], 0)
    earned_left = where(spouse >= 0, earned[safe_spouse], 0)

    if best_reading:
        support = support + where(spouse >= 0, support[safe_spouse], 0)
    else:
        support = _support_at_home(person, period, is_child)
    total = ssi_spousal_child_allocation_total(person, month, each)
    allocations = (
        _less_support(
            person, month, each, total, support / MONTHS_IN_YEAR, is_child, best_reading
        )
        * MONTHS_IN_YEAR
    )
    return (
        np.round(max_(0, unearned_left - allocations), 2),
        np.round(max_(0, earned_left - max_(0, allocations - unearned_left)), 2),
    )


def _parents_at_home(person, period, child):
    """Return the parents of each of these children, one row for each child.

    They are those who live with the child, and their spouses, whatever tax
    units they file in. The last item is the number of these children who
    share the parents: "If more than one child is applying, the allocation is
    prorated between the children" (MC 338 B, line 17).
    """
    own = np.flatnonzero(child)
    first, second = co_resident_parent_indices(person, period)
    unlinked = unlinked_parent(person, period)
    parents = np.sort(
        _allocation_parent_rows(person, period, own, first, second, unlinked), axis=1
    )
    safe_parents = np.maximum(parents, 0)
    # The rows are sorted, so a parent found twice follows their own row.
    is_repeated = np.diff(parents, axis=1, prepend=-1) == 0
    counts = (parents >= 0) & ~is_repeated & ~person("is_child", period)[safe_parents]
    children = np.bincount(parents[counts], minlength=person.count)
    children = max_(1, where(counts, children[safe_parents], 0).max(axis=1))
    return own, safe_parents, counts, children


def _income_from_parents(
    person,
    period,
    parameters,
    unearned,
    earned,
    support,
    is_child,
    month,
    child,
    parents_at_home,
    each,
    stops_deeming,
    best_reading,
):
    """Return monthly parental income for a worker under 18 at an annual rate.

    MC 338 B, section I: the siblings' allocations, one set of exclusions and
    the SSI rate for one parent or for two come off the parents' income. SSI's
    own deemed amount is zero for a child it doesn't find disabled, so the steps
    are repeated here.

    Child support that a parent receives is the child's own income. If there
    are other children at home, on any tax return, it can be for one of them, or
    for several: "If the legal document does not indicate the amount of each
    person's share, divide the payment equally" (POMS SI 00830.420 D.3). The best
    reading takes the lowest income of all divisions.
    """
    own, safe_parents, counts, children = parents_at_home

    def total(values):
        return where(counts, values[safe_parents], 0).sum(axis=1)

    parents_support = np.zeros(person.count)
    parents_support[own] = (
        total(support)
        if best_reading
        else _support_at_home(person, period, is_child)[own]
    )
    whole = ssi_parental_child_allocation_total(person, month, child, each)
    whole_allocations = whole * MONTHS_IN_YEAR
    allocations = (
        _less_support(
            person,
            month,
            each,
            whole,
            parents_support / MONTHS_IN_YEAR,
            is_child,
            best_reading,
        )
        * MONTHS_IN_YEAR
    )
    parents_unearned = total(unearned)
    p = parameters(period).gov.ssa.ssi.amount
    rate = where(counts.sum(axis=1) > 1, p.couple, p.individual)
    disregard = parameters(
        period
    ).gov.states.ca.chhs.wdp.eligibility.income.child_support_share

    def income_with(allocations, own_support):
        allocations = np.round(allocations, 2)[own]
        countable_income = _apply_ssi_exclusions(
            max_(0, total(earned) - max_(0, allocations - parents_unearned)),
            max_(0, parents_unearned - allocations),
            parameters,
            period,
        )
        left = max_(0, countable_income - rate * MONTHS_IN_YEAR) / children
        income = np.zeros(person.count)
        income[own] = (
            where(total(stops_deeming) > 0, 0, left)
            + (1 - disregard) * own_support[own]
        )
        return income

    if not best_reading:
        return income_with(allocations, parents_support)
    # If the support is for this child, the others keep their allocations. If it
    # is for one of them, it isn't this child's income.
    for_this_child = income_with(whole_allocations, parents_support)
    for_another = income_with(allocations, 0 * parents_support)
    # A dollar for another child takes two-thirds of a dollar off this child's
    # income. It can add up to a dollar of the parents' income: nothing below the
    # SSI rate, half a dollar while their unearned income is within the general
    # exclusion, and then a dollar. The lowest income is where that begins. If
    # children share the parents' income, a dollar adds less than two-thirds.
    whole = np.round(whole_allocations, 2)[own]
    most = whole - np.round(allocations, 2)[own]
    general = parameters(period).gov.ssa.ssi.income.exclusions.general * MONTHS_IN_YEAR
    from_earnings = _apply_ssi_exclusions(total(earned), general, parameters, period)
    turning_point = (
        whole
        - parents_unearned
        + general
        + max_(0, rate * MONTHS_IN_YEAR - from_earnings)
    )
    for_others = np.zeros(person.count)
    for_others[own] = where(children > 1, most, min_(max_(0, turning_point), most))
    for_both = income_with(whole_allocations - for_others, parents_support - for_others)
    has_others = person.household.sum(is_child) - is_child > 0
    return where(
        has_others,
        min_(min_(for_this_child, for_another), for_both),
        for_this_child,
    )


def _property_is_open(person, period, parameters, child, parents_at_home):
    """Whether the property passes this model's limit, but not worksheet MC 338 C.

    The worksheet takes "the property limit for one person if there is no spouse
    or for two persons if there is a spouse" and says: "Do not consider the
    property of any other family members in the home." A child under 18 has the
    limit for one, and what the parents have above their own limit counts as the
    child's. The limit of ca_wdp_asset_eligible grows with the tax unit, as in
    the table of letter 25-14.
    """
    p = parameters(period).gov.states.ca.chhs.wdp.eligibility.asset
    own_property = np.asarray(
        person("ssi_countable_resources", period), dtype=np.float64
    )
    has_spouse = _ssi_spouse_index(person, period) >= 0
    counted = _ssi_couple_total(person, period, own_property)
    limit = where(has_spouse, p.two_people, p.base)
    if parents_at_home is not None:
        own, safe_parents, counts, children = parents_at_home
        parents_property = where(counts, own_property[safe_parents], 0).sum(axis=1)
        parents_limit = where(counts.sum(axis=1) > 1, p.two_people, p.base)
        counted, limit = counted.copy(), limit.copy()
        counted[own] = (
            own_property[own] + max_(0, parents_property - parents_limit) / children
        )
        limit[own] = p.base
    return person("ca_wdp_asset_eligible", period) & (counted > limit)


def _is_anyone_in_family(person, period, condition, is_child):
    """Whether it holds for anyone in the tax unit, or in the spouse's.

    A child at home joins the tax units of both parents, married or not.
    """
    holds = person.tax_unit.any(condition) | (
        _total_on_spouses_other_return(person, period, condition) > 0
    )
    own, parents, counts, _ = _parents_at_home(person, period, is_child)
    family = np.column_stack((own, where(counts, parents, own[:, None])))
    in_family = np.zeros(person.count, dtype=bool)
    in_family[family[holds[family].any(axis=1)]] = True
    return holds | person.tax_unit.any(in_family)


def _spousal_deeming_applies(person, period, parameters, spouse_income):
    """Whether the spouse's remaining income joins the worker's budget.

    The worker's status is this program's own disability test, which has no
    substantial gainful activity screen. A spouse who doesn't apply is an
    ineligible spouse, also when aged or disabled (MC 338 instructions,
    section IV, line 3).

    Use a supplied SSI flag only for a worker SSI finds aged, blind or
    disabled. For everyone else calculate deeming under WDP's own rules.
    """
    supplied = annual_input(person, period, "is_ssi_spousal_deeming_applies")
    # 20 CFR 416.1163(d)(1) deems nothing from income "not more than" the
    # difference between the two rates. MC 338, section III, line 6 also deems
    # at exactly the difference.
    p = parameters(period).gov.ssa.ssi.amount
    difference = np.round((p.couple - p.individual) * MONTHS_IN_YEAR, 2)
    calculated = (
        person("ca_wdp_disability_eligible", period)
        & person("ca_wdp_immigration_status_eligible", period)
        & (np.round(spouse_income, 2) > difference)
    )
    if supplied is None:
        return calculated
    return where(person("is_ssi_aged_blind_disabled", period), supplied, calculated)


def _income_limits(person, period, parameters):
    """Return the yearly limits for one and for two: 250% test, SSI/SSP test."""
    p = parameters(period).gov
    state_group = person.household("state_group_str", period)
    share = p.states.ca.chhs.wdp.eligibility.income.limit
    fpg_for_one = p.hhs.fpg.first_person[state_group]
    fpg_for_two = fpg(2, state_group, period, parameters)

    p_january = parameters(period.first_month).gov
    fbr = p_january.ssa.ssi.amount
    standard = p_january.states.ca.cdss.state_supplement.payment_standard
    # MPP 49-050.25 has a lower standard for "disabled children under age 18
    # who are living with a parent, guardian, or relative". Blind children have
    # the standards for blind adults (.253).
    is_blind = person("is_blind", period)
    is_minor = (
        _dependent_or_at_home(person, period)
        & (person("age", period) < standard.dependent.age_limit)
        & ~_ssi_is_married(person, period)
    )
    supplement_for_one = select(
        [is_blind, is_minor],
        [standard.blind.single, standard.dependent.amount],
        default=standard.aged_or_disabled.amount.single,
    )
    # An ineligible spouse "is considered to be in the same category" as the
    # worker (POMS SI 01320.430 C.7). A spouse whom SSI could find aged, blind
    # or disabled has their own.
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    has_category = person("ca_wdp_immigration_status_eligible", period) & (
        person("ca_wdp_disability_eligible", period) | person("is_ssi_aged", period)
    )
    spouse_is_blind = where(
        (spouse >= 0) & has_category[safe_spouse], is_blind[safe_spouse], is_blind
    )
    supplement_for_two = select(
        [is_blind & spouse_is_blind, is_blind | spouse_is_blind],
        [standard.blind.married.two_blind, standard.blind.married.one_blind],
        default=standard.aged_or_disabled.amount.married,
    )
    return (
        (fpg_for_one * share, fpg_for_two * share),
        (
            (fbr.individual + supplement_for_one) * MONTHS_IN_YEAR,
            (fbr.couple + supplement_for_two) * MONTHS_IN_YEAR,
        ),
    )


def _is_below(income, limit, in_whole_dollars=False):
    """Compare yearly income with a yearly limit.

    MC 338, section IV, line 1, takes the countable income "rounded to nearest
    dollar". The worksheet is for one month, with exclusions of $20 and $65, so
    in_whole_dollars rounds one-twelfth of the income, half a dollar up. If the
    month's limit has cents, rounding turns no one away who is below it.
    """
    monthly_income = np.round(income / MONTHS_IN_YEAR, 4)
    whole_dollars = np.floor(monthly_income + 0.5) * MONTHS_IN_YEAR
    # Half of an odd-cent wage ends in half a cent, so keep four decimals.
    limit = np.round(limit, 4)
    is_below = np.round(income, 4) < limit
    has_cents = np.round(limit / MONTHS_IN_YEAR, 2) % 1 > 0
    return where(
        in_whole_dollars, (whole_dollars < limit) | (has_cents & is_below), is_below
    )


def _spouse_income_for_wdp_only_worker(person, period, parameters):
    """Return the year's spouse income, by SSI's steps, without SSI's status test.

    SSI deems nothing to a person it doesn't find aged, blind or disabled, so
    its deemed amounts are zero for a worker who is disabled for this program
    alone. These are the steps of the monthly ssi_unearned_income_deemed_from_
    ineligible_spouse and ssi_earned_income_deemed_from_ineligible_spouse (20
    CFR 416.1163(a) and (b)): the support the spouse pays, the student
    exclusion and the ineligible children's allocations come off. The caller
    applies the comparison in (d).
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    has_ineligible_spouse = (spouse >= 0) & ~person(
        "is_ssi_aged_blind_disabled", period
    )[safe_spouse]
    if not has_ineligible_spouse.any():
        return np.zeros(person.count)

    def after_support(month):
        unearned = (
            person("ssi_unearned_income", month) + _support_adjustment(person, month)
        )[safe_spouse]
        earned = person("ssi_earned_income", month)[safe_spouse]
        support = max_(
            0, add(person, month, ["child_support_expense", "alimony_expense"])
        )[safe_spouse]
        return (
            has_ineligible_spouse * max_(0, unearned - support),
            has_ineligible_spouse * max_(0, earned - max_(0, support - unearned)),
        )

    def student_earnings(month):
        student_earned = person("ssi_student_earned_income", month)[safe_spouse]
        return min_(student_earned, after_support(month)[1])

    total = np.zeros(person.count)
    for month in period.get_subperiods(MONTH):
        unearned, earned = after_support(month)
        earned = max_(
            0,
            earned
            - ssi_student_exclusion(
                person, month, parameters, student_earnings, deemor=True
            ),
        )
        allocations = person("ssi_spousal_deeming_child_allocations", month)
        total += max_(0, unearned + earned - allocations)
    return total


def ca_wdp_annual_spousal_deeming_applies(person, period, parameters):
    """Apply the SSI differential to the screens' annual income budget.

    The worker's status is this program's own disability test, which has no
    substantial gainful activity screen. So a raise that ends SSI's disability
    finding leaves the spouse's income in the budget. Whether the spouse is
    ineligible stays SSI's question.

    Use a supplied SSI flag only for a worker SSI finds aged, blind or
    disabled. For everyone else calculate deeming under WDP's own rules.
    """
    supplied = annual_input(person, period, "is_ssi_spousal_deeming_applies")
    worker = (
        person("ca_wdp_disability_eligible", period)
        & person("ca_wdp_immigration_status_eligible", period)
        & ~person("is_ssi_eligible_spouse", period)
    )
    ssi_deemed_income = add(
        person,
        period,
        [
            "ssi_earned_income_deemed_from_ineligible_spouse",
            "ssi_unearned_income_deemed_from_ineligible_spouse",
        ],
    )
    spouse_income = where(
        person("is_ssi_aged_blind_disabled", period),
        ssi_deemed_income,
        _spouse_income_for_wdp_only_worker(person, period, parameters),
    )
    p = parameters(period).gov.ssa.ssi.amount
    calculated = worker & (spouse_income > (p.couple - p.individual) * MONTHS_IN_YEAR)
    if supplied is None:
        return calculated
    return where(person("is_ssi_aged_blind_disabled", period), supplied, calculated)


def _earlier_income_tests(person, period, parameters):
    """Return the 250% test and the SSI/SSP test without the shared budget.

    These results stand for a person whose entries leave the answer of the
    worksheets open, or whose property is between the two readings of the limit.
    They count the spouse's income in the 250% test only, without allocations,
    and no income of the parents.
    """
    personal_income = person("ca_wdp_countable_income", period)
    spouse_income = (
        _ssi_couple_total(person, period.this_year, personal_income) - personal_income
    )
    deeming_applies = ca_wdp_annual_spousal_deeming_applies(person, period, parameters)
    p = parameters(period).gov
    state_group = person.household("state_group_str", period)
    guideline = where(
        deeming_applies,
        fpg(2, state_group, period, parameters),
        p.hhs.fpg.first_person[state_group],
    )
    limit = guideline * p.states.ca.chhs.wdp.eligibility.income.limit
    unearned_income = max_(
        person("ssi_unearned_income", period)
        + _support_adjustment(person, period)
        - person("ca_wdp_disability_income", period),
        0,
    )
    p_january = parameters(period.first_month).gov
    fbr = p_january.ssa.ssi.amount
    supplement = p_january.states.ca.cdss.state_supplement.payment_standard
    monthly_standard = where(
        person("ssi_claim_is_joint", period) | deeming_applies,
        fbr.couple + supplement.aged_or_disabled.amount.married,
        fbr.individual + supplement.aged_or_disabled.amount.single,
    )
    return (
        personal_income + where(deeming_applies, spouse_income, 0) < limit,
        _apply_ssi_exclusions(0, unearned_income, parameters, period)
        < monthly_standard * MONTHS_IN_YEAR,
    )


def _possible_disability_income(person, period, parameters):
    """Return an adult's own income that may or may not be disability income.

    The worker's disability income is exempt. That holds for Social Security
    that turned from a disability into a retirement benefit, but not for a
    railroad annuity after that age (Santa Clara County's handbook). The
    entries don't tell it from other Social Security, railroad or veterans
    benefits. Disability benefits that are entered as such are exempt already.
    """
    age = person("age", period)
    full_retirement_age = parameters(
        period
    ).gov.ssa.social_security.full_retirement_age_by_birth_year.calc(
        person("birth_year", period)
    )
    reaches_it = (age + 1) * MONTHS_IN_YEAR > full_retirement_age
    is_younger = age * MONTHS_IN_YEAR < full_retirement_age

    def amount(name):
        return max_(0, _in_cents(person, period, [name]))

    social_security = max_(
        0,
        amount("social_security")
        - amount("social_security_disability")
        - where(reaches_it, 0, amount("social_security_retirement")),
    )
    return where(
        person("is_child", period),
        0,
        social_security
        + amount("veterans_benefits")
        + is_younger * amount("railroad_benefits"),
    )


def _january_pay(person, period, months, stored, estimate):
    """Return January pay and the index of a single later gap, if any."""
    sim = person.simulation
    name = "ssi_earned_income"
    holder = sim.get_holder(name)
    fallback = where((stored == 0) & (estimate > 0.5), estimate, stored)
    # Pay set after the build isn't in the original rows, so they no longer
    # tell which month is missing.
    replacements = getattr(holder, "_ltss_set_inputs", ())
    if any(date in (period.first_month, period) for _, date in replacements):
        return fallback, None

    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people", {})
    if not people or not has_input_for_period(sim, name, period):
        return fallback, None

    # The saved rows precede expansion. Repeating them is safe only when
    # the axes leave every person's SSI earnings unchanged.
    axes = situation.get("axes") or []
    if (not axes and person.count > len(people)) or any(
        axis["name"] == name for group in axes for axis in group
    ):
        return fallback, None

    check = getattr(holder.variable, "check_set_value", None)
    if not callable(check):
        return fallback, None

    def entry(pay, month):
        value = pay.get(str(month)) if isinstance(pay, dict) else None
        if value is None:
            return np.nan
        try:
            amount = check(value)
        except (TypeError, ValueError, ArithmeticError):
            return np.nan
        # Core marks omitted rows in sparse inputs with negative zero.
        return np.nan if amount == 0 and np.signbit(amount) else amount

    entries = np.asarray(
        [[entry(row.get(name), month) for month in months] for row in people.values()],
        dtype=np.float64,
    )
    reported = np.round(np.resize(entries[:, 0], person.count), 2)
    missing = ~np.isfinite(entries[:, 1:])
    count = np.resize(missing.sum(axis=1), person.count)
    # With several gaps, keep the estimate if wages remain after January.
    balance = np.round(estimate - reported, 2)
    entered = np.isfinite(reported)
    use_report = entered & ((count <= 1) | (balance <= 0.50))
    january = where(use_report, reported, fallback)
    gap = where(
        entered & (stored == 0) & (count == 1),
        np.resize(missing.argmax(axis=1) + 1, person.count),
        -1,
    )
    return january, gap


def ca_wdp_income_tests(person, period, parameters):
    """Test each person's income month by month for the 250% and SSI/SSP limits.

    Under 19, passing both tests keeps both satisfied for the rest of the
    year or until the month of the 19th birthday (42 CFR 435.926). The annual
    answer uses a majority of months.

    MC 338 (250% test) and MC 338 A (SSI/SSP test) share this budget. The
    worker's own disability income is exempt. With spousal deeming, what is
    left of the spouse's income joins the worker's before one set of
    exclusions, against the limit for two. The SSI/SSP test leaves out the
    earnings of the people who apply, but not an ineligible spouse's.

    Spouses who both work and apply combine their incomes, both without
    disability income. If they don't pass both tests together, each is tested
    again with the other as an ineligible spouse. One application has to pass
    both tests, so the results are those of the couple's application if it
    passes both, and otherwise those of the worker's own.

    What is left of the parents' income is unearned income of a worker under
    18 (MC 338 B, section III). Nothing is deemed if a parent in the home gets
    SSI/SSP or is in the program too, so the parents are tested first. Before
    FIRST_MODELED_YEAR the model has no property limit and no minimum state
    supplement to test them with, so it leaves the parents' income out.

    Some entries leave open whose income an amount is, whose child someone is,
    whether a worker under 18 is in school or whether a benefit is for a
    disability. Then the tests run with the reading that is best for the worker
    and with the one that is worst. If the two disagree, or if a reading in
    between can have another answer, the earlier results stand. They also stand
    if the property is above the limit of worksheet MC 338 C and within this
    model's limit. If one applicant's answer is open, the earlier results stand
    for the whole family. Otherwise, a family could lose a member's earlier
    result without getting the lawful one of another.
    """
    p = parameters(period).gov
    sources = p.ssa.ssi.income.sources
    p_income = p.states.ca.chhs.wdp.eligibility.income
    is_child = _is_unmarried_child(person, period, parameters)
    support = _support_for_children(person, period, is_child)
    unearned = (
        _yearly_total(
            person,
            period,
            "ssi_unearned_income",
            _in_cents(
                person,
                period,
                [
                    "child_support_received"
                    if name == "ssi_child_support_income"
                    else name
                    for name in sources.unearned
                ],
            ),
        )
        - support
    )
    earned_parts = _in_cents(person, period, sources.earned)
    disability_income = _yearly_total(
        person,
        period,
        "ca_wdp_disability_income",
        _in_cents(person, period, p_income.sources.disability),
    )
    applies = (
        person("ca_wdp_disability_eligible", period)
        & person("ca_wdp_work_eligible", period)
        & person("ca_wdp_immigration_status_eligible", period)
    )
    child = applies & _ssi_parental_deeming_child(person, period)
    own_support = is_child * (
        _in_cents(person, period, ["child_support_received"]) - support
    )
    own_unearned = max_(
        0, unearned - disability_income - p_income.child_support_share * own_support
    )

    # Premiums under a salary-reduction agreement are not wages (POMS SI
    # 00820.102), neither the worker's nor a spouse's or parent's.
    premiums = min_(
        max_(0, _in_cents(person, period, ["employment_income"])),
        max_(0, _in_cents(person, period, ["pre_tax_health_insurance_premiums"])),
    )
    months = period.get_subperiods(MONTH)
    supplied = [monthly_input(person, month, "ssi_earned_income") for month in months]
    # Core can store month selectors on a yearly variable as years
    # starting in those months. January alone also denotes an annual input.
    shifted = [month.start.period(YEAR) for month in months]
    has_schedule = any(
        has_input_for_period(person.simulation, "ssi_earned_income", date)
        for date in shifted[1:]
    )
    if has_schedule and all(value is None for value in supplied):
        supplied = [
            monthly_input(person, date, "ssi_earned_income") for date in shifted
        ]
    monthly_pay = [
        np.zeros(person.count)
        if value is None
        else np.round(np.asarray(value, dtype=np.float64), 2)
        for value in supplied
    ]
    has_pay = np.any(np.asarray(monthly_pay[1:]) > 0, axis=0)
    started_work = ~has_pay
    # Without an entry, the model takes everyone aged 5 to 17 for a student.
    is_school_entered = any(
        has_input_for_period(person.simulation, name, period)
        for name in ("is_full_time_student", "is_in_k12_school")
    )
    is_known_student = is_school_entered | ~person("is_child", period)
    annual_earned = max_(
        0,
        _yearly_total(person, period, "ca_wdp_gross_earned_income", earned_parts)
        - premiums,
    )
    # MC 338, line 15, and MC 338 B, line 8, take the impairment-related work
    # expenses of the people who apply off the earnings.
    impairment = _work_expenses(
        person,
        period,
        "medicaid_ltss_impairment_related_work_expenses",
        "medicaid_ltss_irwe_working_when_paid",
    )
    # A net loss from self-employment comes off the earned income "of the
    # individual or spouse" (POMS SI 00820.210 A.2), and 20 CFR 416.1161(a)(15)
    # and (24) leave out the work expenses of a spouse or parent who is blind
    # or gets Social Security disability benefits.
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    blind = _work_expenses(person, period, "medicaid_ltss_blind_work_expenses")
    annual_pay = earned_parts - premiums
    entered_pay = _yearly_total(person, period, "ssi_earned_income", annual_pay)
    if has_schedule:
        # Monthly entries of one person store zero for everybody without any.
        is_yearly = ~has_pay & (entered_pay != 0)
        # Each source has already been rounded to cents in double precision.
        rest = np.round(annual_pay - np.sum(monthly_pay, axis=0), 2)
        january, gap = _january_pay(person, period, months, monthly_pay[0], rest)
        monthly_pay[0] = where(has_pay, january, monthly_pay[0])
        if gap is not None:
            # Subtract any restored January payment before filling the gap.
            balance = np.round(annual_pay - np.sum(monthly_pay, axis=0), 2)
            fill = has_pay & (balance > 0.5)
            for index in range(1, MONTHS_IN_YEAR):
                monthly_pay[index] = where(
                    fill & (gap == index), balance, monthly_pay[index]
                )
        entered_pay = where(is_yearly, entered_pay, annual_pay)
    annual_pay = entered_pay
    # 20 CFR 416.1161(a)(2) and (3) exclude need-based aid and income
    # already counted for that aid.
    has_need_based_aid = person("ssi_receives_public_income_maintenance", period)

    def after_support(month):
        index = month.start.month - 1
        pay = where(has_pay, monthly_pay[index] * MONTHS_IN_YEAR, annual_pay)
        adjusted = (
            pay
            + where(spouse >= 0, min_(0, pay[safe_spouse]), 0)
            - where(
                person("social_security_disability", period) > 0, impairment[index], 0
            )
            - where(person("is_blind", period), blind[index], 0)
        )
        return tuple(
            where(has_need_based_aid, 0, income)
            for income in _after_support(person, period, unearned, adjusted)
        )

    by_month = {}
    for index, month in enumerate(months):
        if index and all(
            np.array_equal(values[index], values[0])
            for values in (monthly_pay, impairment, blind)
        ):
            by_month[month] = by_month[months[0]]
        else:
            by_month[month] = after_support(month)
    # MC 338 B uses the student's actual wages. SSI's stored student
    # amount can reflect January alone when Core stored rolling years.
    if any(value is not None for value in supplied):
        limit = p.ssa.ssi.income.exclusions.blind_or_disabled_working_student.age_limit
        student = person("is_full_time_student", period) & (
            person("age", period) < limit
        )
        student_wages = {
            month: where(
                student,
                max_(0, where(has_pay, monthly_pay[i], annual_pay / MONTHS_IN_YEAR)),
                0,
            )
            for i, month in enumerate(months)
        }
    else:
        student_wages = {
            month: person("ssi_student_earned_income", month) for month in months
        }

    def student_pay(month):
        return student_wages[month]

    def spouse_student_pay(month):
        return where(student_pay(month) > 0, by_month[month][1] / MONTHS_IN_YEAR, 0)

    both_apply = (spouse >= 0) & applies & applies[safe_spouse]
    poverty_limits, ssi_ssp_limits = _income_limits(person, period, parameters)
    fewest_own, most_own = _numbers_of_own_children(person, period, is_child)
    possible_disability_income = _possible_disability_income(person, period, parameters)
    # Before FIRST_MODELED_YEAR the model has no property limit.
    has_property_limit = period.start.year >= FIRST_MODELED_YEAR
    deems_from_parents = has_property_limit and child.any()
    parents_at_home = (
        _parents_at_home(person, period, child) if deems_from_parents else None
    )
    property_is_open = has_property_limit & applies
    if property_is_open.any():
        property_is_open = applies & _property_is_open(
            person, period, parameters, child, parents_at_home
        )

    def income_tests(best_reading, from_parents, own_benefits_count):
        """Test the worker's own application and the couple's.

        own_benefits_count says whether the benefits that may be for a
        disability count as the income of the people who apply. Also return
        whether the spouse's income counts in the worker's own application.
        """
        spouse_unearned, spouse_earned = _ineligible_spouse_income(
            person,
            period,
            month,
            deemor_unearned,
            spouse_earned_after_exclusion,
            support,
            is_child,
            allocations_best if best_reading else allocations_worst,
            best_reading,
        )
        counts_spouse = _spousal_deeming_applies(
            person, period, parameters, spouse_unearned + spouse_earned
        )
        excluded = student_exclusion * (best_reading | is_known_student)
        earned_after_expenses = (
            max_(0, earned - np.round(excluded, 2)) - impairment_expenses
        )
        own = own_unearned + from_parents
        if not own_benefits_count:
            own = max_(0, own - possible_disability_income)

        def is_income_below(own_earned, limits, in_whole_dollars=False):
            limit_for_one, limit_for_two = limits
            countable_income = _apply_ssi_exclusions(
                max_(0, own_earned + counts_spouse * spouse_earned),
                own + counts_spouse * spouse_unearned,
                parameters,
                period,
            )
            couple_countable_income = _apply_ssi_exclusions(
                max_(0, own_earned + own_earned[safe_spouse]),
                own + own[safe_spouse],
                parameters,
                period,
            )
            own_limit = where(counts_spouse, limit_for_two, limit_for_one)
            return (
                _is_below(countable_income, own_limit, in_whole_dollars),
                both_apply
                & _is_below(couple_countable_income, limit_for_two, in_whole_dollars),
            )

        # Only MC 338 rounds the income. MC 338 A and a child's MC 338 B don't.
        own_250_percent, couple_250_percent = is_income_below(
            earned_after_expenses, poverty_limits, in_whole_dollars=~is_child
        )
        own_ssi_ssp, couple_ssi_ssp = is_income_below(0 * earned, ssi_ssp_limits)
        couple_passes = couple_250_percent & couple_ssi_ssp
        return (
            couple_passes | own_250_percent,
            couple_passes | own_ssi_ssp,
            counts_spouse,
        )

    def settled_tests(from_parents_at_worst, from_parents_at_best):
        """Keep the earlier results if the answer is open.

        Also return who passes for sure and who may pass.
        """
        *worst, counts_at_worst = income_tests(False, from_parents_at_worst, True)
        *best, counts_at_best = income_tests(True, from_parents_at_best, False)
        passes_at_worst, passes_at_best = worst[0] & worst[1], best[0] & best[1]
        passes_at_both = passes_at_worst & passes_at_best
        # If the spouse's income counts at worst only, so does the limit for two.
        # Then own benefits also have to pass with the limit for one.
        if (counts_at_worst != counts_at_best).any():
            *between, _ = income_tests(True, from_parents_at_best, True)
            passes_at_both &= between[0] & between[1]
        # If the spouse's income counts at worst only, a number of children in
        # between can bring the limit for two with less of that income.
        may_pass = (
            passes_at_worst | passes_at_best | (counts_at_worst != counts_at_best)
        )
        is_open = (may_pass & ~passes_at_both) | property_is_open
        results = worst
        if is_open.any():
            is_open |= _is_anyone_in_family(person, period, applies & is_open, is_child)
            earlier = _earlier_income_tests(person, period, parameters)
            results = [where(is_open, was, now) for was, now in zip(earlier, worst)]
        return (
            results,
            passes_at_both & ~property_is_open,
            may_pass,
        )

    if deems_from_parents:
        receives_ssi_ssp = _receives_ssi_ssp(person, period)
        may_participate = applies & person("ca_wdp_asset_eligible", period)

    def from_parents(each, best_reading, passes):
        # A parent whose own answer is open may be in the program or not.
        return _income_from_parents(
            person,
            period,
            parameters,
            deemor_unearned,
            deemor_earned,
            support,
            is_child,
            month,
            child,
            parents_at_home,
            each,
            receives_ssi_ssp | (may_participate & passes),
            best_reading,
        )

    def monthly_tests():
        results, passes_for_sure, may_pass = settled_tests(0, 0)
        if not deems_from_parents:
            return results
        # An uncertain child link can mean nothing is deemed.
        results, _, _ = settled_tests(
            from_parents(allocations_worst, False, passes_for_sure),
            where(
                np.isfinite(fewest_own),
                0,
                from_parents(allocations_best, True, may_pass),
            ),
        )
        return results

    # MC 338 B, line 8, has a student deduction. MC 338 has none. With deemor,
    # the limit is that of one person, and not of a couple.
    # Keep annual units throughout so a twelfth of a cent is never lost.
    # Reuse the worksheet when its inputs stay the same.
    previous = None
    # Core divides a monthly age entered once for the year by twelve. Its months
    # add up to the age, and those of a worker of 10 or over to 120 or more.
    total_age = np.round(add(person, period, ["age_in_month"]), 1)
    is_entered_once = (total_age < 10 * MONTHS_IN_YEAR) & (person("age", period) >= 19)
    under_19 = [
        where(is_entered_once, total_age, person("age_in_month", month)) < 19
        for month in months
    ]
    continuous = np.zeros(person.count, dtype=bool)
    counts = np.zeros((3, person.count), dtype=int)
    for index, month in enumerate(months):
        earned = where(has_pay, monthly_pay[index] * MONTHS_IN_YEAR, annual_earned)
        impairment_expenses = impairment[index]
        student_exclusion = (
            is_child
            * MONTHS_IN_YEAR
            * ssi_student_exclusion(person, month, parameters, student_pay, deemor=True)
        )
        deemor_unearned, deemor_earned = by_month[month]
        spouse_earned_after_exclusion = max_(
            0,
            deemor_earned
            - MONTHS_IN_YEAR
            * ssi_student_exclusion(
                person, month, parameters, spouse_student_pay, deemor=True
            ),
        )
        allocation_base = None
        if has_schedule:
            # SSI subtracts its own student-adjusted earnings from the
            # allocation. Replace just that amount for rolling-year inputs.
            rates = parameters(month).gov.ssa.ssi.amount
            stored = max_(
                0, person("ssi_earned_income", month)
            ) - ssi_student_exclusion(
                person,
                month,
                parameters,
                lambda m: person("ssi_student_earned_income", m),
                family_budget=True,
            )
            actual = max_(
                0, where(has_pay, monthly_pay[index], annual_pay / MONTHS_IN_YEAR)
            ) - ssi_student_exclusion(
                person, month, parameters, student_pay, family_budget=True
            )
            allocation_base = rates.couple - rates.individual + stored - actual
        allocations_worst = _child_allocations(
            person,
            month,
            parameters,
            applies & is_child,
            fewest_own,
            False,
            allocation_base,
        )
        allocations_best = _child_allocations(
            person,
            month,
            parameters,
            applies & is_child,
            most_own,
            True,
            allocation_base,
        )
        current = (
            earned,
            impairment_expenses,
            student_exclusion,
            deemor_unearned,
            deemor_earned,
            spouse_earned_after_exclusion,
            allocations_worst,
            allocations_best,
        )
        if previous is None or any(
            not np.array_equal(a, b) for a, b in zip(previous, current)
        ):
            poverty, ssi = monthly_tests()
            previous = current
        # Keep the cached worksheet unchanged when the pay history changes.
        started_work |= monthly_pay[index] > 0
        together = started_work & poverty & ssi
        # Cover lasts through the month of the 19th birthday.
        continuous &= under_19[max(index - 1, 0)]
        continuous |= under_19[index] & together
        counts += (np.stack((poverty, ssi, together)) & started_work) | continuous
    poverty, ssi, together = counts > MONTHS_IN_YEAR // 2
    return poverty & (~ssi | together), ssi
