"""Monthly parental deeming, shared by SSI and state supplements."""

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_earnings,
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_blind_or_disabled_working_student_exclusion_monthly import (
    ssi_budget_earned_in_month,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._deeming_parents import (
    _deeming_parents,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._parent_pool import (
    _deeming_ended,
    _with_spouse_unit,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._parent_support_paid import (
    support_paid_from_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_child_allocation_scope import (
    ssi_parental_child_allocation_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_parent_allocation import (
    _ssi_ineligible_parent_allocation,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_eligible_apart_from_means,
    _ssi_reported_apart,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_has_ineligible_resident_parent import (
    _ssi_has_ineligible_resident_parent,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    _ssi_parental_deeming_child,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parent_supplement import (
    _ssi_parent_supplement_level,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.is_ssi_ineligible_parent import (
    _ssi_ineligible_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def ssi_parental_deeming_recipients(person, period):
    """Children among whom SSI divides a parent's deemed income."""
    # The means tests depend on deeming. Use SSI status before those tests.
    return _ssi_eligible_apart_from_means(person, period) & person("is_child", period)


def _parents_sharing_a_home_with_guests(person, period, parents, guest):
    """Pair two unmarried parents when only a guest breaks the two-return test."""
    year = period.this_year
    home = person.household
    unit = person.tax_unit
    candidate = (
        parents
        & home.any(guest)
        & (home.sum(parents) == 2)
        & (unit.sum(parents) == 1)
        & (person("ssi_co_resident_spouse_index", year) < 0)
        & ~person("ssi_receives_public_income_maintenance", year)
    )
    # As in _second_parent_elsewhere, every other blind or disabled child
    # on these returns must name both parents. Neither may be absent.
    first, second = co_resident_parent_indices(person, year)
    shared = (
        (first >= 0)
        & (second >= 0)
        & (first != second)
        & parents[first]
        & parents[second]
    )
    child = person("is_child", year) & person("is_ssi_aged_blind_disabled", year)
    candidate &= ~unit.any(child & ~guest & ~shared)
    candidate &= home.any(shared & child & (unit.sum(parents) == 1))
    candidate &= ~person("ssi_public_institution_exclusion_applies", period)
    candidate &= ~person("ssi_in_public_institution_full_month", period)
    row = np.arange(person.count)
    other = where(candidate, home.sum(row * parents) - row, 0).astype(int)
    couple = person.marital_unit.reference_entity.members_entity_id
    apart = (couple == couple[other]) & person.marital_unit(
        "marital_unit_lived_apart", year
    )
    return candidate & candidate[other] & ~apart, other


def _child_deeming_limit(person, period, parameters, child_support_excluded=True):
    """Deemed unearned income that would reduce this child's SSI to zero."""
    p = parameters(period).gov.ssa.ssi.income.exclusions
    student = person("ssi_blind_or_disabled_working_student_exclusion_monthly", period)
    earned = max_(0, person("ssi_earned_income", period) - student - p.earned)
    unearned = (
        person("ssi_unearned_income", period)
        - child_support_excluded * person("ssi_child_support_exclusion", period)
        + person("ssi_in_kind_support_and_maintenance_monthly", period)
    )
    # Once unearned income uses the general exclusion, each further dollar
    # reduces payment dollar for dollar. Before then it displaces a dollar
    # of the exclusion from wages, only part of which SSI counts.
    share = 1 - p.earned_share
    remaining = person("ssi_amount_if_eligible", period) - earned * share
    below_general = min_(0, remaining) / where(share > 0, share, 1)
    return max_(0, p.general - unearned + max_(0, remaining) + below_general)


def ssi_parental_deemed_income(
    person,
    period,
    parameters,
    allocations=None,
    recipients=None,
    unearned=None,
    *,
    split_between_children=True,
    deeming_children=None,
    earned_income=None,
    support_deducted=True,
    support_off_unearned=True,
    child_support_excluded=True,
    pooled_support=None,
):
    """Income deemed to each eligible child from ineligible parents in a month.

    20 CFR 416.1165. `allocations` gives each person's ineligible-child
    allocation; it defaults to SSI's. A state supplement whose own rules
    define an ineligible child more narrowly passes its own allocations, so
    its parental budget follows its rules while SSI's stays unchanged.
    `recipients` can replace the SSI recipient set for a state program.
    `unearned` gives each person's own unearned income; it defaults to SSI's,
    which leaves out the interest and dividends 416.1161(a)(26) excludes. A
    program that counts them passes its own.
    `split_between_children` follows SSI by default. A program that budgets
    each child separately can use the full amount for each recipient.
    `deeming_children` can replace the federal child definition for both
    the recipients and the parents who deem to them.
    `earned_income` lets a state supply its own monthly earnings per person.
    `support_deducted` is False, for everyone or per person, where a program
    doesn't take off the support a parent pays. `support_off_unearned` is
    False for a state that takes it off earnings only, not off unearned
    income first. `child_support_excluded` is False, for everyone or per
    person, where a program counts a child's support payments in full when it
    divides the parents' income between the children.
    `pooled_support` replaces the individual deduction with monthly payments
    per person taken once from the deeming parents' combined earnings.
    """
    federal_recipients = recipients is None and deeming_children is None
    if recipients is None:
        recipients = ssi_parental_deeming_recipients(person, period)
    tax_unit = person.tax_unit
    year = period.this_year
    ineligible_parent = person("is_ssi_ineligible_parent", year)
    federal_children = deeming_children is None
    allocation_name = "ssi_ineligible_parent_allocation"
    supplied = annual_input(person, period, allocation_name)
    separate = person.filled_array(False)
    if federal_children:
        # 42 USC 1382c(f)(2)(B) waives both income and resource deeming.
        # 20 CFR 416.1160(d) deems a parent's income only to that parent's own
        # child, so a guest on the return takes no share of the host's.
        # 20 CFR 416.1165(g)(6): "we do not deem your ineligible parent's
        # income to you" once the $30 facility rate applies. 416.1160(d),
        # 416.1165 and 416.1167: a protected absence (416.212(b)) keeps the
        # community arrangement and the child's share.
        # A child who can't get SSI, such as a CAPI child, isn't on the rate.
        arrangement = person("ssi_federal_living_arrangement", period)
        on_facility_rate = (
            arrangement == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        ) & _ssi_eligible_apart_from_means(person, period)
        resident_parent = _ssi_has_ineligible_resident_parent(person, period)
        deeming_children = (
            _ssi_parental_deeming_child(person, year)
            & ~person("ssi_resource_deeming_waiver", period)
            & ~on_facility_rate
            & resident_parent
        )
        first, second = co_resident_parent_indices(person, year)
        linked = (first >= 0) | (second >= 0)
        if np.any(linked & deeming_children):
            unit = tax_unit.reference_entity.members_entity_id
            partner = person("ssi_co_resident_spouse_index", year)
            one = person("parent_1_id", year)
            two = person("parent_2_id", year)
            both = (one != 0) & (two != 0) & (one != two)
            no_income = (person("ssi_earned_income", year) == 0) & (
                person("ssi_unearned_income", year) == 0
            )

            def outside_without_income(row):
                spouse_row = partner[row]
                return (row < 0) | (
                    (unit[row] != unit)
                    & no_income[row]
                    & (
                        (spouse_row < 0)
                        | ((unit[spouse_row] != unit) & no_income[spouse_row])
                    )
                )

            # A fully identified child of another family takes no share
            # of the worker's income (416.1160(d)).
            deeming_children &= ~(
                both
                & linked
                & outside_without_income(first)
                & outside_without_income(second)
            )
            # A lone resident parent can file separately from the child.
            # Keep existing spouse and two-parent pools intact.
            parent = np.maximum(first, second)
            separate = (
                deeming_children
                & ((first >= 0) ^ (second >= 0))
                & (unit[parent] != unit)
                & (partner[parent] < 0)
                & ineligible_parent[parent]
            )
        if federal_recipients:
            # A barred parent contributes neither income nor a second
            # parent's allowance, even on a shared return (416.1165(d)(3)).
            barred = person("ssi_public_institution_exclusion_applies", period)
            ineligible_parent = ineligible_parent & ~barred
    else:
        if annual_input(person, period, "is_ssi_ineligible_parent") is None:
            ineligible_parent = _ssi_ineligible_parent(
                person, year, parameters, deeming_children
            )
    # Core fills absent annual entries with zero. Preserve an explicit zero
    # and compute every other parent's own allowance, including after bars.
    recompute = federal_recipients and np.any(barred)
    if supplied is None and federal_children and not recompute:
        allowance = person(allocation_name, year)
    else:
        allowance = _ssi_ineligible_parent_allocation(
            person, period if recompute else year, parameters, ineligible_parent
        )
        if recompute:
            annual = _ssi_ineligible_parent_allocation(
                person, year, parameters, person("is_ssi_ineligible_parent", year)
            )
            allowance = where(person.household.any(barred), allowance, annual)
    if supplied is not None:
        entered = reported(person, allocation_name, year)
        allowance = where(entered, supplied, allowance)
    parental_allowance = tax_unit.sum(allowance) / MONTHS_IN_YEAR
    eligible_child = recipients & deeming_children
    # 416.1160(d): a parent's spouse who lives with the child is an ineligible
    # parent too, so a deeming spouse who files in another tax unit joins the
    # pool.
    ineligible_parent, spouse, spouse_files_elsewhere, parental_allowance, left = (
        _deeming_parents(
            person,
            period,
            parameters,
            ineligible_parent,
            eligible_child,
            parental_allowance,
        )
    )
    if supplied is not None:
        # _deeming_parents leaves the whole array alone when a yearly
        # allowance exists. Restore its monthly calculation for other units.
        apart = _ssi_reported_apart(person, period) & (
            person("ssi_co_resident_spouse_index", year) >= 0
        )
        if np.any(apart):
            rate = _ssi_ineligible_parent_allocation(
                person, period, parameters, ineligible_parent
            )
            rate = where(entered, supplied, rate)
            rate = rate + where(left & spouse_files_elsewhere, rate[spouse], 0)
            parental_allowance = where(
                tax_unit.any(apart),
                tax_unit.sum(rate) / MONTHS_IN_YEAR,
                parental_allowance,
            )
    if federal_children:
        guest = recipients & ~resident_parent & tax_unit.any(ineligible_parent)
        if np.any(guest):
            paired, other = _parents_sharing_a_home_with_guests(
                person, period, ineligible_parent, guest
            )
            paired &= ~spouse_files_elsewhere
            spouse = where(paired, other, spouse)
            spouse_files_elsewhere = spouse_files_elsewhere | paired
            # 416.1165(d)(3)(i) deducts one couple rate from both incomes.
            if np.any(paired):
                level = _ssi_parent_supplement_level(person, year, parameters)
                couple_allowance = (
                    parameters(year).gov.ssa.ssi.amount.couple
                    + max_(level, level[other]) / MONTHS_IN_YEAR
                )
                parental_allowance = where(
                    tax_unit.any(paired) & (supplied is None or ~tax_unit.any(entered)),
                    tax_unit.sum(paired * couple_allowance),
                    parental_allowance,
                )
    eligible_child = eligible_child & ~_deeming_ended(
        person, period, spouse_files_elsewhere
    )
    redirect = np.any(separate)
    if redirect:
        separate &= eligible_child
        parental_allowance = where(
            separate, allowance[parent] / MONTHS_IN_YEAR, parental_allowance
        )
        # Count the child once, with siblings on the parent's return.
        pool_row = where(separate, parent, np.arange(person.count))

    def _earned_for(month):
        if earned_income is None:
            # SI 00820.210 B.2.c takes a parent's excess business loss off
            # the earnings of the spouse in the home.
            return ssi_budget_earned_in_month(
                person, month, parent_wages=person("ssi_parent_monthly_wages", month)
            )
        if callable(earned_income):
            return earned_income(month)
        return earned_income

    def _student_earned_for(month):
        earned = _earned_for(month)
        if earned_income is None:
            usual = min_(person("ssi_student_earned_income", month), max_(0, earned))
            entered = person("ssi_parent_monthly_wages", month) >= 0
            if not np.any(entered):
                return usual
        counted = ssi_student_earnings(person, month, parameters, earned)
        if earned_income is None:
            return where(entered, counted, usual)
        return counted

    earned = _earned_for(period)
    if unearned is None:
        unearned = person("ssi_unearned_income", period)

    if pooled_support is None:
        # 416.1161(a)(10): leave out the support each parent pays.
        support_from_unearned, support_from_earned = support_paid_from_income(
            person, period, unearned * support_off_unearned, earned, support_deducted
        )
        unearned = unearned - support_from_unearned
        earned = earned - support_from_earned
    else:
        # No individual deduction from wages or student earnings in this case.
        support_from_earned = 0

    def parent_total(values):
        total = tax_unit.sum(
            values * ineligible_parent
            + where(spouse_files_elsewhere, values[spouse], 0)
        )
        if redirect:
            total = where(separate, (values * ineligible_parent)[parent], total)
        return eligible_child * total

    def pool_total(values):
        if redirect:
            values = np.bincount(
                pool_row, weights=values, minlength=person.count
            ).astype(np.result_type(values, np.int32))
        total = _with_spouse_unit(
            person, spouse, spouse_files_elsewhere, tax_unit.sum(values)
        )
        return total[pool_row] if redirect else total

    # SI 00820.510 E.1 applies one exclusion to the combined wages of
    # working student parents. The child's earnings never enter this pool.
    parental_earned_income = parent_total(earned) - ssi_student_exclusion(
        person,
        period,
        parameters,
        lambda month: parent_total(
            max_(0, _student_earned_for(month) - support_from_earned)
        ),
        family_budget=True,
        deemor=True,
        pool_any=lambda mask: pool_total(mask & eligible_child) > 0,
    )
    if pooled_support is not None:
        # Use the same parents for support and wages, including a spouse
        # filing separately. Excess support cannot reduce unearned income.
        support = parent_total(pooled_support)
        # Compare cents at the cap, but keep the original monthly fractions
        # below it. Annual amounts need not divide evenly by twelve.
        wages_cents = np.rint(parental_earned_income * 100).astype(np.int64)
        support_cents = np.rint(support * 100).astype(np.int64)
        parental_earned_income = where(
            wages_cents > support_cents, parental_earned_income - support, 0
        )
    parental_unearned_income = parent_total(unearned)

    # The allocation total already reaches the children of a parent's spouse
    # who files in another tax unit, so it takes no spouse-unit addition.
    child_allocations = eligible_child * ssi_parental_child_allocation_total(
        person, period, eligible_child, allocations, left
    )
    parental_allocations = eligible_child * parental_allowance

    # To understand this ordering of operations, see Example 4 of
    # https://www.law.cornell.edu/cfr/text/20/416.1165#h.

    parental_unearned_income -= child_allocations
    remaining_child_allocations = max_(0, -parental_unearned_income)
    parental_unearned_income = max_(0, parental_unearned_income)
    parental_earned_income = max_(
        0, parental_earned_income - remaining_child_allocations
    )

    net_parental_deemed_income = _apply_ssi_exclusions(
        parental_earned_income,
        parental_unearned_income,
        parameters,
        period,
        monthly=True,
    )

    net_parental_deemed_income = max_(
        0, net_parental_deemed_income - parental_allocations
    )

    # 416.1165(e)(2) divides the pooled income among both units' eligible
    # children.
    divisor = where(split_between_children, pool_total(eligible_child), 1)
    income = net_parental_deemed_income / max_(1, divisor)
    shared = eligible_child & (divisor > 1)
    if federal_children and np.any(shared):
        # SI 01320.630 C and E.2: only children still receiving a payment
        # share the excess. Each pass caps at least one more child's share.
        limit = _child_deeming_limit(person, period, parameters, child_support_excluded)
        # Only redistribute while at least one sibling remains below limit;
        # otherwise keep full income on the remaining child(ren) for spenddown.
        for _ in range(int(np.max(divisor))):
            remaining = shared & (income < limit)
            has_recipient = pool_total(remaining) > 0
            active = shared & has_recipient
            excess = where(active, max_(0, income - limit), 0)
            if not np.any(excess):
                break
            extra = pool_total(excess) / max_(1, pool_total(remaining))
            income = where(active, min_(income, limit), income) + remaining * extra
    return where(eligible_child, income, 0)
