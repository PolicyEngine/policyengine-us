from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._apply_medicaid_optional_senior_or_disabled_exclusions import (
    _apply_medicaid_optional_senior_or_disabled_exclusions,
)
from policyengine_us.variables.gov.hhs.medicaid.income._applies_ssi_support_rule import (
    applies_ssi_support_rule,
)
from policyengine_us.variables.gov.hhs.medicaid.income.deemed.from_ineligible_parent._medicaid_parental_deeming import (
    medicaid_deeming_age,
    medicaid_parental_deeming_children,
    medicaid_parental_deeming_parents,
    va_child_allocation_total,
    va_deeming_child_count,
    va_deeming_parent_rows,
    va_parent_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_earned_in_month,
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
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
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_child_allocation_monthly import (
    ssi_child_allocation,
)


class medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly(
    Variable
):
    value_type = float
    entity = Person
    label = "Medicaid optional senior or disabled unearned income deemed from ineligible parent"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1165",
        "https://www.ecfr.gov/current/title-20/section-416.1161#p-416.1161(a)(10)",
        "https://www.govinfo.gov/link/uscode/42/1396b",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-020-00/0805-020-15/",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396a.htm",
        "https://www.ecfr.gov/current/title-42/section-435.601#p-435.601(d)(2)",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-020-00/0805-020-05-definition-of-living-with-a-parent/",
        # PDF pages 57, 65, 83, 87, 90, 96
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=57",
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person,
            period,
            "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent",
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        state = person.household("state_code_str", period)
        missouri = state == "MO"
        virginia = state == "VA"
        eligible_child = medicaid_parental_deeming_children(person, period, state)
        ineligible_parent = medicaid_parental_deeming_parents(
            person, period, parameters, state, eligible_child
        )
        va_children = virginia & eligible_child
        tax_unit = person.tax_unit
        # A deeming spouse who files in another tax unit joins the pool, as in
        # SSI's parental deeming.
        ineligible_parent, spouse, spouse_files_elsewhere, parental_allowance, left = (
            _deeming_parents(
                person,
                period,
                parameters,
                ineligible_parent,
                eligible_child,
                add(tax_unit, period, ["ssi_ineligible_parent_allocation"]),
            )
        )
        spouse_files_elsewhere = spouse_files_elsewhere & ~virginia
        eligible_child = eligible_child & ~_deeming_ended(
            person, period, spouse_files_elsewhere
        )
        earned = ssi_earned_in_month(person, period)
        # A state that counts the interest and dividends SSI excludes counts
        # a parent's too. Connecticut deems "the deemor's gross unearned
        # income" (UPM 5020.70), which UPM 5020.75 C applies to medical
        # assistance.
        unearned = person("medicaid_senior_or_disabled_unearned_income", period)
        # 20 CFR 416.1161(a)(10): leave out the support each parent pays, as
        # SSI and Virginia (M0530.020 B.4) do.
        support_from_unearned, support_from_earned = support_paid_from_income(
            person,
            period,
            unearned,
            earned,
            applies_ssi_support_rule(person, period, ["VA"]),
        )
        unearned = unearned - support_from_unearned
        earned = earned - support_from_earned

        def student_earned(month):
            return max_(
                0, person("ssi_student_earned_income", month) - support_from_earned
            )

        def parent_total(values):
            return eligible_child * tax_unit.sum(
                values * ineligible_parent
                + where(spouse_files_elsewhere, values[spouse], 0)
            )

        def pool_any(mask):
            return (
                _with_spouse_unit(
                    person,
                    spouse,
                    spouse_files_elsewhere,
                    tax_unit.sum(mask & eligible_child & ~virginia),
                )
                > 0
            )

        # 42 CFR 435.601(b)/(d) & 20 CFR 416.1161(a)(27): exclude an
        # ineligible working student parent's earnings before deeming.
        parental_earned_income = parent_total(earned) - ssi_student_exclusion(
            person,
            period,
            parameters,
            lambda month: parent_total(student_earned(month)),
            family_budget=True,
            deemor=True,
            pool_any=pool_any,
        )

        parental_unearned_income = parent_total(unearned)

        # Non-209(b) states retain SSI's allocation scope under
        # 42 USC 1396a(r)(2) and 42 CFR 435.601(d)(2)-(3).
        age = medicaid_deeming_age(person, period, state)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.deeming
        allocation_child = (age < p.ineligible_child_age_limit[state]) & (
            ~p.ineligible_child_requires_nonblind_nondisabled[state].astype(bool)
            | ~person("is_ssi_aged_blind_disabled", period)
        )
        allocations = person("ssi_ineligible_child_allocation_monthly", period)
        if np.any(missouri | virginia):
            # MHABD 0805.020.15 step 1 allocates for minor nonapplicants.
            # Without an application flag, treat blind or disabled children
            # meeting Medicaid's immigration test as applicants. The shared
            # allocation also excludes reported public maintenance payments.
            mo_applicant = person("is_ssi_aged_blind_disabled", period) & person(
                "is_medicaid_immigration_status_eligible", period
            )
            mo_sibling = (
                ~mo_applicant
                & ~person("receives_ssi", period)
                & ~_ssi_is_married(person, period.this_year, co_resident=True)
            )
            # M0530.002 B.2 and F.1 allow nondisabled minors and students
            # under 21, including married children. The state age limit and
            # disability condition are already in allocation_child.
            va_sibling = (age < 18) | person("is_full_time_student", period.this_year)
            sibling = allocation_child & where(missouri, mo_sibling, va_sibling)
            allocations = where(
                missouri | virginia,
                ssi_child_allocation(person, period, parameters, sibling) * sibling,
                allocations,
            )
        allocations = allocations * allocation_child
        # The allocation total already reaches the children of a parent's
        # spouse who files in another tax unit.
        child_allocations = eligible_child * ssi_parental_child_allocation_total(
            person, period, eligible_child, allocations, left
        )
        # Missouri and Virginia base the allowance on the number of deeming
        # parents (MHABD 0805.020.15, M0530.302 and M0530.303).
        ssi = parameters(period).gov.ssa.ssi.amount
        deeming_parents = tax_unit.sum(
            ineligible_parent.astype(int) + spouse_files_elsewhere.astype(int)
        )
        count_eligible_children = _with_spouse_unit(
            person,
            spouse,
            spouse_files_elsewhere,
            tax_unit.sum(eligible_child & ~virginia),
        )
        if np.any(va_children):
            rows = va_deeming_parent_rows(
                person, period, ineligible_parent, va_children
            )
            va_earned = va_parent_total(rows, earned) - ssi_student_exclusion(
                person,
                period,
                parameters,
                lambda month: va_parent_total(rows, student_earned(month)),
                family_budget=True,
                deemor=True,
            )
            parental_earned_income = where(
                va_children, va_earned, parental_earned_income
            )
            parental_unearned_income = where(
                va_children, va_parent_total(rows, unearned), parental_unearned_income
            )
            va_siblings = virginia & sibling
            sib_rows = va_deeming_parent_rows(
                person, period, ineligible_parent, va_siblings
            )
            child_allocations = where(
                va_children,
                va_child_allocation_total(
                    person, rows, sib_rows, allocations, va_children, va_siblings
                ),
                child_allocations,
            )
            deeming_parents = where(
                va_children, np.sum(rows >= 0, axis=1), deeming_parents
            )
            count_eligible_children = where(
                va_children,
                va_deeming_child_count(rows, va_children),
                count_eligible_children,
            )
        state_allowance = where(
            deeming_parents == 2, ssi.couple, deeming_parents * ssi.individual
        )
        use_state_allowance = missouri
        if np.any(virginia) and (
            annual_input(person, period, "ssi_ineligible_parent_allocation") is None
        ):
            use_state_allowance = missouri | virginia
        parental_allocations = eligible_child * where(
            use_state_allowance, state_allowance, parental_allowance
        )

        parental_unearned_income -= child_allocations
        remaining_child_allocations = max_(0, -parental_unearned_income)
        parental_unearned_income = max_(0, parental_unearned_income)
        parental_earned_income = max_(
            0, parental_earned_income - remaining_child_allocations
        )

        general_disregard = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.disregard.individual[
            state
        ]
        # Missouri deems parental income in the SSI order: the $20
        # exclusion comes off before the $65 and the half (DSS Manual
        # § 0805.020.15 steps 4-6), unlike its applicant budget.
        net_parental_deemed_income = where(
            missouri,
            _apply_ssi_exclusions(
                parental_earned_income,
                parental_unearned_income,
                parameters,
                period,
                general_exclusion=general_disregard,
                monthly=True,
            ),
            _apply_medicaid_optional_senior_or_disabled_exclusions(
                parental_earned_income * MONTHS_IN_YEAR,
                parental_unearned_income * MONTHS_IN_YEAR,
                state,
                general_disregard,
                parameters,
                period,
            )
            / MONTHS_IN_YEAR,
        )
        net_parental_deemed_income = max_(
            0, net_parental_deemed_income - parental_allocations
        )

        income = np.zeros_like(count_eligible_children, dtype=float)
        mask = count_eligible_children > 0
        income[mask] = net_parental_deemed_income[mask] / count_eligible_children[mask]
        return where(eligible_child, income, 0)
