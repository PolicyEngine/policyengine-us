from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.deemed.from_ineligible_parent._medicaid_parental_deeming import (
    medicaid_parental_deeming_children,
    medicaid_parental_deeming_parents,
    va_deeming_parent_rows,
)
from policyengine_us.variables.gov.hhs.medicaid.income._apply_medicaid_optional_senior_or_disabled_exclusions import (
    _apply_medicaid_optional_senior_or_disabled_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._parent_pool import (
    _spouse_filing_elsewhere,
    _with_spouse_unit,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_child_allocation_scope import (
    ssi_parental_child_allocation_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_child_allocation_monthly import (
    ssi_child_allocation,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    unlinked_parent,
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
        "https://www.govinfo.gov/link/uscode/42/1396b",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-020-00/0805-020-15/",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396a.htm",
        "https://www.ecfr.gov/current/title-42/section-435.601#p-435.601(d)(2)",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-020-00/0805-020-05-definition-of-living-with-a-parent/",
        # PDF pages 57, 83, 87, 90, 96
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
        uses_parent_rows = np.zeros_like(eligible_child)
        if np.any(va_children):
            first, second, uses_parent_rows = va_deeming_parent_rows(
                person, period, ineligible_parent, va_children
            )
            # Use the tax-unit pool for children without resolved parent rows.
            ineligible_parent = ineligible_parent & (
                ~virginia | unlinked_parent(person, period.this_year)
            )
        tax_unit = person.tax_unit
        # A deeming spouse who files in another tax unit joins the pool, as in
        # SSI's parental deeming.
        spouse, spouse_files_elsewhere = _spouse_filing_elsewhere(
            person, period, ineligible_parent
        )
        spouse_files_elsewhere = spouse_files_elsewhere & ~virginia
        earned = person("ssi_earned_income", period)
        unearned = person("ssi_unearned_income", period)

        parental_earned_income = eligible_child * tax_unit.sum(
            earned * ineligible_parent
            + where(spouse_files_elsewhere, earned[spouse], 0)
        )

        parental_unearned_income = eligible_child * tax_unit.sum(
            unearned * ineligible_parent
            + where(spouse_files_elsewhere, unearned[spouse], 0)
        )

        # Non-209(b) states retain SSI's allocation scope under
        # 42 USC 1396a(r)(2) and 42 CFR 435.601(d)(2)-(3).
        age = person("age", period.this_year)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.deeming
        allocation_child = (age < p.ineligible_child_age_limit[state]) & (
            ~p.ineligible_child_requires_nonblind_nondisabled[state].astype(bool)
            | ~person("is_ssi_aged_blind_disabled", period)
        )
        allocations = person("ssi_ineligible_child_allocation_monthly", period)
        if np.any(missouri):
            # MHABD 0805.020.15 step 1 allocates for a minor nonapplicant,
            # including a married sibling. Use the Medicaid child class.
            mo_sibling = (
                missouri
                & allocation_child
                & ~person("is_ssi_aged_blind_disabled", period)
            )
            allocations = where(
                missouri,
                ssi_child_allocation(person, period, parameters, mo_sibling),
                allocations,
            )
        allocations = allocations * allocation_child
        # The allocation total already reaches the children of a parent's
        # spouse who files in another tax unit.
        child_allocations = eligible_child * ssi_parental_child_allocation_total(
            person, period, eligible_child, allocations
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
            tax_unit.sum(eligible_child & ~uses_parent_rows),
        )
        if np.any(uses_parent_rows):
            parental_earned_income = where(
                uses_parent_rows,
                where(first >= 0, earned[first], 0)
                + where(second >= 0, earned[second], 0),
                parental_earned_income,
            )
            parental_unearned_income = where(
                uses_parent_rows,
                where(first >= 0, unearned[first], 0)
                + where(second >= 0, unearned[second], 0),
                parental_unearned_income,
            )
            deeming_parents = where(
                uses_parent_rows,
                (first >= 0).astype(int) + (second >= 0),
                deeming_parents,
            )
            # Children with the same parents share their combined budget.
            parent_pairs = np.sort(
                np.column_stack((first[uses_parent_rows], second[uses_parent_rows])),
                axis=1,
            )
            _, pair, counts = np.unique(
                parent_pairs, axis=0, return_inverse=True, return_counts=True
            )
            count_eligible_children[uses_parent_rows] = counts[pair]
        state_allowance = where(
            deeming_parents == 2, ssi.couple, deeming_parents * ssi.individual
        )
        use_state_allowance = missouri
        if np.any(virginia) and (
            annual_input(person, period, "ssi_ineligible_parent_allocation") is None
        ):
            use_state_allowance = missouri | virginia
        parental_allowance = add(tax_unit, period, ["ssi_ineligible_parent_allocation"])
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
