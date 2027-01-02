"""Monthly parental deeming, shared by SSI and state supplements."""

from policyengine_us.model_api import *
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
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    _ssi_parental_deeming_child,
    monthly_child_status,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.is_ssi_ineligible_parent import (
    _ssi_ineligible_parent,
)


def ssi_parental_deeming_recipients(person, period, *, child=None):
    """Children among whom SSI divides a parent's deemed income."""
    # The means tests depend on deeming. Use SSI status before those tests.
    if child is None:
        child = monthly_child_status(person, period, include_birthday=True)
    return _ssi_eligible_apart_from_means(person, period) & child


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
    tax_unit = person.tax_unit
    year = period.this_year
    ineligible_parent = person("is_ssi_ineligible_parent", year)
    federal_children = deeming_children is None
    child = person("is_child", year)
    use_annual_parents = False
    if federal_children:
        child = monthly_child_status(person, period, include_birthday=True)
        # 42 USC 1382c(f)(2)(B) waives both income and resource deeming.
        # 20 CFR 416.1165(g)(6): "we do not deem your ineligible parent's
        # income to you" once the $30 facility rate applies. 416.1160(d),
        # 416.1165 and 416.1167: a protected absence (416.212(b)) keeps the
        # community arrangement and the child's share.
        # A child who can't get SSI, such as a CAPI child, isn't on the rate.
        arrangement = person("ssi_federal_living_arrangement", period)
        on_facility_rate = (
            arrangement == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        ) & _ssi_eligible_apart_from_means(person, period)
        deeming_children = (
            _ssi_parental_deeming_child(person, year, child=child)
            & ~person("ssi_resource_deeming_waiver", period)
            & ~on_facility_rate
        )
        # The facility rate alone does not change which parents we read.
        use_annual_parents = np.array_equal(
            deeming_children,
            _ssi_parental_deeming_child(person, year) & ~on_facility_rate,
        )
    if recipients is None:
        recipients = ssi_parental_deeming_recipients(person, period, child=child)
    if use_annual_parents:
        parental_allowance = add(tax_unit, period, ["ssi_ineligible_parent_allocation"])
        if federal_recipients:
            # A barred parent contributes neither income nor a second
            # parent's allowance, even on a shared return (416.1165(d)(3)).
            barred = person("ssi_public_institution_exclusion_applies", period)
            ineligible_parent = ineligible_parent & ~barred
            if (
                np.any(barred)
                and annual_input(person, period, "ssi_ineligible_parent_allocation")
                is None
            ):
                allowance = _ssi_ineligible_parent_allocation(
                    person, period, parameters, ineligible_parent
                )
                parental_allowance = where(
                    person.household.any(barred),
                    tax_unit.sum(allowance) / MONTHS_IN_YEAR,
                    parental_allowance,
                )
    else:
        if annual_input(person, period, "is_ssi_ineligible_parent") is None:
            ineligible_parent = _ssi_ineligible_parent(
                person, year, parameters, deeming_children
            )
        if federal_recipients:
            barred = person("ssi_public_institution_exclusion_applies", period)
            ineligible_parent = ineligible_parent & ~barred
        if annual_input(person, period, "ssi_ineligible_parent_allocation") is None:
            allowance = _ssi_ineligible_parent_allocation(
                person, year, parameters, ineligible_parent
            )
            if federal_recipients and np.any(barred):
                # Only the monthly spouse link drops a barred spouse's allowance.
                allowance = where(
                    person.household.any(barred),
                    _ssi_ineligible_parent_allocation(
                        person, period, parameters, ineligible_parent
                    ),
                    allowance,
                )
            parental_allowance = tax_unit.sum(allowance) / MONTHS_IN_YEAR
        else:
            parental_allowance = add(
                tax_unit, period, ["ssi_ineligible_parent_allocation"]
            )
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
    eligible_child = eligible_child & ~_deeming_ended(
        person, period, spouse_files_elsewhere
    )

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
            person,
            period,
            unearned * support_off_unearned,
            earned,
            support_deducted,
            include_verified_alimony=federal_children,
        )
        unearned = unearned - support_from_unearned
        earned = earned - support_from_earned
    else:
        # No individual deduction from wages or student earnings in this case.
        support_from_earned = 0

    def parent_total(values):
        return eligible_child * tax_unit.sum(
            values * ineligible_parent
            + where(spouse_files_elsewhere, values[spouse], 0)
        )

    def pool_total(values):
        return _with_spouse_unit(
            person, spouse, spouse_files_elsewhere, tax_unit.sum(values)
        )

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
