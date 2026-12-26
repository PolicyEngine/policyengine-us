"""The yearly income budget of California's 250% Working Disabled Program."""

from policyengine_us.model_api import *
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
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    _ssi_parental_deeming_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    unlinked_parent,
)


def _in_cents(person, period, variables):
    """Add stored yearly amounts in 64-bit, each rounded to the cent."""
    return sum(
        np.round(np.asarray(add(person, period, [variable]), dtype=np.float64), 2)
        for variable in variables
    )


def _yearly_total(person, period, total, parts):
    """Return the sum of the parts, or the total itself where it was entered.

    Amounts are stored in 32-bit, so a stored total of several can miss a cent.
    """
    stored = _in_cents(person, period, [total])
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


def _ineligible_spouse_income(person, period, parameters, unearned, earned):
    """Return what is left of the spouse's yearly unearned and earned income.

    These are SSI's steps (20 CFR 416.1163(a) and (b)): after the support, the
    student exclusion and the ineligible children's allocations come off,
    unearned income first. SSI's own deemed amounts are zero for a worker it
    doesn't find disabled, so the steps are repeated here.
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    unearned_left = where(spouse >= 0, unearned[safe_spouse], 0) / MONTHS_IN_YEAR
    earned_left = where(spouse >= 0, earned[safe_spouse], 0) / MONTHS_IN_YEAR

    def student_earnings(month):
        is_student = person("ssi_student_earned_income", month)[safe_spouse] > 0
        return is_student * earned_left

    total_unearned = np.zeros(person.count)
    total_earned = np.zeros(person.count)
    for month in period.get_subperiods(MONTH):
        after_exclusion = max_(
            0,
            earned_left
            - ssi_student_exclusion(
                person, month, parameters, student_earnings, deemor=True
            ),
        )
        allocations = person("ssi_spousal_deeming_child_allocations", month)
        total_unearned += max_(0, unearned_left - allocations)
        total_earned += max_(0, after_exclusion - max_(0, allocations - unearned_left))
    return np.round(total_unearned, 2), np.round(total_earned, 2)


def _parents_deemed_income(
    person, period, parameters, unearned, earned, child, stops_deeming
):
    """Return what the parents' yearly income leaves for each worker under 18.

    MC 338 B, section I: the siblings' allocations, one set of exclusions and
    the SSI rate for one parent or for two come off. The parents are those who
    live with the child, and their spouses, whatever tax units they file in.
    SSI's own deemed amount is zero for a child it doesn't find disabled, so
    the steps are repeated here.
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

    def total(values):
        return where(counts, values[safe_parents], 0).sum(axis=1)

    allocations = np.round(
        sum(
            ssi_parental_child_allocation_total(person, month, child)
            for month in period.get_subperiods(MONTH)
        ),
        2,
    )[own]
    parents_unearned = total(unearned)
    countable_income = _apply_ssi_exclusions(
        max_(0, total(earned) - max_(0, allocations - parents_unearned)),
        max_(0, parents_unearned - allocations),
        parameters,
        period,
    )
    p = parameters(period).gov.ssa.ssi.amount
    rate = where(counts.sum(axis=1) > 1, p.couple, p.individual)
    left = max_(0, countable_income - rate * MONTHS_IN_YEAR)
    # "If more than one child is applying, the allocation is prorated between
    # the children" (line 17).
    children = np.bincount(parents[counts], minlength=person.count)
    deemed = np.zeros(person.count)
    deemed[own] = where(total(stops_deeming) > 0, 0, left) / max_(
        1, where(counts, children[safe_parents], 0).max(axis=1)
    )
    return deemed


def _spousal_deeming_applies(person, period, parameters, spouse_income):
    """Whether the spouse's remaining income joins the worker's budget.

    The worker's status is this program's own disability test, which has no
    substantial gainful activity screen. A spouse who doesn't apply is an
    ineligible spouse, also when aged or disabled (MC 338 instructions,
    section IV, line 3).

    A supplied annual flag takes precedence, as when the screens read
    is_ssi_spousal_deeming_applies directly.
    """
    supplied = annual_input(person, period, "is_ssi_spousal_deeming_applies")
    if supplied is not None:
        return np.asarray(supplied, dtype=bool)
    # 20 CFR 416.1163(d)(1) deems nothing from income "not more than" the
    # difference between the two rates. MC 338, section III, line 6 also deems
    # at exactly the difference.
    p = parameters(period).gov.ssa.ssi.amount
    difference = np.round((p.couple - p.individual) * MONTHS_IN_YEAR, 2)
    return (
        person("ca_wdp_disability_eligible", period)
        & person("ca_wdp_immigration_status_eligible", period)
        & (np.round(spouse_income, 2) > difference)
    )


def _income_limits(person, period, parameters):
    """Return the yearly limits for one and for two: 250% test, SSI/SSP test."""
    p = parameters(period).gov
    state_group = person.household("state_group_str", period)
    share = p.states.ca.chhs.wdp.eligibility.income.limit
    fpg_for_one = p.hhs.fpg.first_person[state_group]
    fpg_for_two = fpg_for_one + p.hhs.fpg.additional_person[state_group]

    p_january = parameters(period.first_month).gov
    fbr = p_january.ssa.ssi.amount
    standard = p_january.states.ca.cdss.state_supplement.payment_standard
    # MPP 49-050.25 has a lower standard for "disabled children under age 18
    # who are living with a parent, guardian, or relative", but not for blind
    # children (.253).
    # NOTE: every blind worker has the aged or disabled standard here, not the
    # higher one for the blind.
    is_disabled_minor = (
        person("is_tax_unit_dependent", period)
        & (person("age", period) < standard.dependent.age_limit)
        & ~person("is_blind", period)
    )
    supplement_for_one = where(
        is_disabled_minor,
        standard.dependent.amount,
        standard.aged_or_disabled.amount.single,
    )
    supplement_for_two = standard.aged_or_disabled.amount.married
    return (
        (fpg_for_one * share, fpg_for_two * share),
        (
            (fbr.individual + supplement_for_one) * MONTHS_IN_YEAR,
            (fbr.couple + supplement_for_two) * MONTHS_IN_YEAR,
        ),
    )


def _is_below(income, limit):
    # Half of an odd-cent wage ends in half a cent, so keep four decimals.
    return np.round(income, 4) < np.round(limit, 4)


def ca_wdp_income_tests(person, period, parameters):
    """Return whether each person passes the 250% test and the SSI/SSP test.

    MC 338 (250% test) and MC 338 A (SSI/SSP test) share this budget. The
    worker's own disability income is exempt. With spousal deeming, what is
    left of the spouse's income joins the worker's before one set of
    exclusions, against the limit for two. The SSI/SSP test leaves out the
    earnings of the people who apply, but not an ineligible spouse's.

    Spouses who both work and apply combine their incomes, both without
    disability income. If they are over the limit, each is tested again with
    the other as an ineligible spouse.

    What is left of the parents' income is unearned income of a worker under
    18 (MC 338 B, section III). Nothing is deemed if a parent in the home gets
    SSI/SSP or is in the program too, so the parents are tested first.
    """
    p = parameters(period).gov
    sources = p.ssa.ssi.income.sources
    p_income = p.states.ca.chhs.wdp.eligibility.income
    unearned = _yearly_total(
        person,
        period,
        "ssi_unearned_income",
        _in_cents(person, period, sources.unearned),
    )
    earned_parts = _in_cents(person, period, sources.earned)
    earned = _yearly_total(person, period, "ca_wdp_gross_earned_income", earned_parts)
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
    child_support = child * _in_cents(person, period, ["child_support_received"])
    own_unearned = max_(
        0, unearned - disability_income - p_income.child_support_share * child_support
    )

    # SSI leaves pretax health premiums out of a spouse's or parent's wages.
    premiums = min_(
        max_(0, _in_cents(person, period, ["employment_income"])),
        max_(0, _in_cents(person, period, ["pre_tax_health_insurance_premiums"])),
    )
    deemors_income = _after_support(
        person,
        period,
        unearned,
        _yearly_total(person, period, "ssi_earned_income", earned_parts - premiums),
    )
    spouse_unearned, spouse_earned = _ineligible_spouse_income(
        person, period, parameters, *deemors_income
    )
    counts_spouse = _spousal_deeming_applies(
        person, period, parameters, spouse_unearned + spouse_earned
    )
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    both_apply = (spouse >= 0) & applies & applies[safe_spouse]
    poverty_limits, ssi_ssp_limits = _income_limits(person, period, parameters)

    def is_income_below(own_unearned, own_earned, limits):
        limit_for_one, limit_for_two = limits
        countable_income = _apply_ssi_exclusions(
            own_earned + counts_spouse * spouse_earned,
            own_unearned + counts_spouse * spouse_unearned,
            parameters,
            period,
        )
        couple_countable_income = _apply_ssi_exclusions(
            own_earned + own_earned[safe_spouse],
            own_unearned + own_unearned[safe_spouse],
            parameters,
            period,
        )
        return _is_below(
            countable_income, where(counts_spouse, limit_for_two, limit_for_one)
        ) | (both_apply & _is_below(couple_countable_income, limit_for_two))

    def income_tests(own_unearned):
        return (
            is_income_below(own_unearned, earned, poverty_limits),
            is_income_below(own_unearned, 0 * earned, ssi_ssp_limits),
        )

    passes_250_percent, passes_ssi_ssp = income_tests(own_unearned)
    if not child.any():
        return passes_250_percent, passes_ssi_ssp
    receives_ssi_ssp = add(person, period, ["ssi", "ca_state_supplement_person"]) > 0
    is_in_program = (
        applies
        & passes_250_percent
        & passes_ssi_ssp
        & person("ca_wdp_asset_eligible", period)
    )
    return income_tests(
        own_unearned
        + _parents_deemed_income(
            person,
            period,
            parameters,
            *deemors_income,
            child,
            receives_ssi_ssp | is_in_program,
        )
    )
