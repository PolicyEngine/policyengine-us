from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_COMMON_FIXED_VARS = (
    "ar_income_tax_before_non_refundable_credits_unit",
    "ar_income_tax_before_refundable_credits",
    "ar_income_tax",
)

_JOINT_FIXED_VARS = ("ar_income_tax_before_non_refundable_credits_joint",)

_SEPARATE_FIXED_VARS = (
    "ar_agi_indiv",
    "ar_taxable_income_indiv",
    "ar_income_tax_before_non_refundable_credits_indiv",
)


class ar_claims_retirement_or_disability_benefits_exemption_person(Variable):
    value_type = bool
    entity = Person
    label = "Person claims the Arkansas retirement or disability benefits exemption"
    documentation = (
        "Whether an Arkansas head or spouse claims the $6,000 retirement or "
        "disability benefits exemption on Line 18 rather than waiving it to "
        "claim the 65 Special personal tax credit on Line 7A or to qualify "
        "for the Low Income Tax Tables under A.C.A. § 26-51-301(h). Filers "
        "choose whichever yields lower Arkansas income tax."
    )
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-301/",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-307/",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2017R/Public/ACT141.pdf#page=5",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2023R/Public/ACT358.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=13",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=14",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        p_retirement = parameters(
            period
        ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
        sim = person.simulation

        eligible_pension = person(
            "ar_retirement_or_disability_benefits_exemption_person", period
        )
        military_retirement = person("ar_military_retirement_income_person", period)
        act_141_choice = (
            p_retirement.military_retirement_fully_exempt
            and not p_retirement.military_retirement_allows_remaining_cap
        )

        # If the capped exemption itself was supplied as an explicit input,
        # waiving cannot change it; infer whether a subsection (a) exemption
        # was claimed from the supplied amount.
        if has_input_for_period(
            sim,
            "ar_capped_retirement_or_disability_benefits_exemption_person",
            period,
        ):
            capped = person(
                "ar_capped_retirement_or_disability_benefits_exemption_person",
                period,
            )
            if p_retirement.military_retirement_fully_exempt:
                if p_retirement.military_retirement_allows_remaining_cap:
                    return capped > military_retirement
                return (capped > 0) & (capped != military_retirement)
            return capped > 0

        if p_retirement.military_retirement_fully_exempt:
            if p_retirement.military_retirement_allows_remaining_cap:
                remaining_cap = max_(p_retirement.cap - military_retirement, 0)
                potential_exemption = min_(eligible_pension, remaining_cap)
            else:
                civilian_exempt = min_(eligible_pension, p_retirement.cap)
                potential_exemption = max_(civilian_exempt - military_retirement, 0)
        else:
            potential_exemption = min_(
                eligible_pension + military_retirement, p_retirement.cap
            )

        has_exemption = potential_exemption > 0
        # Under 2018-2022 Act 141 §3, a filer with both civilian pension and
        # military retirement could elect the civilian exemption even when it
        # was smaller than military retirement (e.g. reflected in supplied AGI
        # or ar_exemptions).
        civilian_exempt_act141 = min_(eligible_pension, p_retirement.cap)

        # Non-retirement exemptions/adjustments in ar_exemptions.
        non_retirement_exempt = person("us_govt_interest_person", period) + person(
            "ar_other_subtractions", period
        )
        # Always-exempt components of ar_exemptions (excluding the optional
        # subsection (a) retirement exemption).
        always_exempt = non_retirement_exempt + where(
            p_retirement.military_retirement_fully_exempt,
            military_retirement,
            0,
        )

        # If ar_exemptions was supplied directly, infer whether the supplied
        # total includes the optional subsection (a) retirement exemption
        # rather than assuming it was claimed (e.g. ar_exemptions=0 means waived).
        if has_input_for_period(sim, "ar_exemptions", period):
            supplied_exempt = person("ar_exemptions", period)
            if act_141_choice:
                supplied_ret = supplied_exempt - non_retirement_exempt
                return (
                    (eligible_pension > 0)
                    & (supplied_ret > 1e-3)
                    & (np.abs(supplied_ret - military_retirement) > 1e-3)
                )
            return has_exemption & (supplied_exempt > always_exempt + 1e-3)

        # Scope override guards to the filing path each tax unit can use.
        tax_unit = person.tax_unit
        if any(has_input_for_period(sim, v, period) for v in _COMMON_FIXED_VARS):
            return has_exemption

        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        married_person = (filing_status == statuses.JOINT) | (
            filing_status == statuses.SEPARATE
        )
        files_sep_overridden = has_input_for_period(sim, "ar_files_separately", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        line_23_always_exempt = always_exempt - person("ar_other_subtractions", period)
        max_possible_total_income = (
            person("ar_gross_income_indiv", period) - line_23_always_exempt
        )
        spouse_has_loss = tax_unit.any(head_or_spouse & (max_possible_total_income < 0))
        if files_sep_overridden:
            forced_sep = tax_unit("ar_files_separately", period)
            can_use_joint_person = ~forced_sep
            can_use_sep_person = forced_sep
        else:
            can_use_joint_person = np.ones_like(married_person, dtype=bool)
            can_use_sep_person = married_person & ~spouse_has_loss

        # If ar_agi_joint was supplied directly, infer whether the supplied AGI
        # reflects a claimed or waived retirement exemption (including 2018-2022
        # Act 141 §3 smaller-civilian elections and equal pension/military-pay ties).
        default_claims = has_exemption.copy()
        agi_joint_supplied = has_input_for_period(sim, "ar_agi_joint", period)
        if agi_joint_supplied:
            supplied_agi = person("ar_agi_joint", period)
            gross_j = person("ar_gross_income_joint", period)
            mil_pay = max_(person("military_service_income", period), 0)
            if act_141_choice:
                exempt_if_false = non_retirement_exempt + military_retirement
                exempt_if_true = non_retirement_exempt + civilian_exempt_act141
                can_elect_civilian = (eligible_pension > 0) & (
                    np.abs(civilian_exempt_act141 - military_retirement) > 1e-3
                )
            else:
                exempt_if_false = always_exempt
                exempt_if_true = always_exempt + potential_exemption
                can_elect_civilian = has_exemption

            agi_false_mil_keep = gross_j - exempt_if_false
            agi_true_mil_keep = gross_j - exempt_if_true
            agi_false_mil_waive = agi_false_mil_keep + mil_pay
            agi_true_mil_waive = agi_true_mil_keep + mil_pay

            if has_input_for_period(
                sim, "ar_claims_military_service_income_exemption", period
            ):
                claims_mil = tax_unit(
                    "ar_claims_military_service_income_exemption", period
                )
                err_false = where(
                    claims_mil,
                    np.abs(supplied_agi - agi_false_mil_keep),
                    np.abs(supplied_agi - agi_false_mil_waive),
                )
                err_true = where(
                    claims_mil,
                    np.abs(supplied_agi - agi_true_mil_keep),
                    np.abs(supplied_agi - agi_true_mil_waive),
                )
                inferred_claim = can_elect_civilian & (err_true + 1e-3 < err_false)
            else:
                err_ft = np.abs(supplied_agi - agi_false_mil_keep)
                err_ff = np.abs(supplied_agi - agi_false_mil_waive)
                err_tt = np.abs(supplied_agi - agi_true_mil_keep)
                err_tf = np.abs(supplied_agi - agi_true_mil_waive)
                err_false = min_(err_ft, err_ff)
                err_true = min_(err_tt, err_tf)
                # On an exact tie between (claims_ret=False, claims_mil=True)
                # and (claims_ret=True, claims_mil=False), waiving the
                # retirement exemption while keeping the military exclusion
                # yields at least as low tax (and preserves 65 Special for
                # aged filers).
                inferred_claim = can_elect_civilian & (err_true + 1e-3 < err_false)
            default_claims = where(
                can_use_joint_person & can_elect_civilian,
                inferred_claim,
                default_claims,
            )

        # If ar_personal_credits_base, ar_personal_credits_potential, or
        # ar_personal_credits was supplied directly and implies 65 Special
        # credit(s) beyond aged filers who have no retirement exemption,
        # enforce the minimum number of individual aged waivers required by
        # A.C.A. § 26-51-307(d)(1) without over-forcing both spouses when only
        # one 65 Special credit was claimed.
        p_pc = parameters(period).gov.states.ar.tax.income.credits.personal
        aged = person("age", period) >= p_pc.age_threshold
        forced_waive_65_special = np.zeros_like(married_person, dtype=bool)
        min_aged_waivers = np.zeros(person.count, dtype=int)
        pc_base_supplied = has_input_for_period(sim, "ar_personal_credits_base", period)
        pc_pot_supplied = has_input_for_period(
            sim, "ar_personal_credits_potential", period
        )
        pc_supplied = has_input_for_period(sim, "ar_personal_credits", period)
        if pc_base_supplied or pc_pot_supplied or pc_supplied:
            blind = person("is_blind", period)
            deaf = person("is_deaf", period)
            fs_extra = (filing_status == statuses.SURVIVING_SPOUSE) | (
                filing_status == statuses.HEAD_OF_HOUSEHOLD
            )
            count_no_special = tax_unit.sum(
                head_or_spouse
                * (1 + aged.astype(int) + blind.astype(int) + deaf.astype(int))
            ) + fs_extra.astype(int)
            base_no_special = count_no_special * p_pc.amount.base
            aged_special_amt = max_(p_pc.amount.aged_special, 1)
            dep_credits = tax_unit("ar_personal_credit_dependent", period) + tax_unit(
                "ar_personal_credit_disabled_dependent", period
            )
            if pc_base_supplied:
                excess = max_(
                    tax_unit("ar_personal_credits_base", period) - base_no_special, 0
                )
                implied_special = np.round(excess / aged_special_amt).astype(int)
            elif pc_pot_supplied:
                excess = max_(
                    tax_unit("ar_personal_credits_potential", period)
                    - dep_credits
                    - base_no_special,
                    0,
                )
                implied_special = np.round(excess / aged_special_amt).astype(int)
            else:
                excess = max_(
                    tax_unit("ar_personal_credits", period)
                    - dep_credits
                    - base_no_special
                    - 1e-3,
                    0,
                )
                implied_special = np.ceil(excess / aged_special_amt).astype(int)

            aged_no_exemption = tax_unit.sum(
                head_or_spouse & aged & ~has_exemption
            ).astype(int)
            aged_with_exemption = tax_unit.sum(
                head_or_spouse & aged & has_exemption
            ).astype(int)
            needed_waivers = np.maximum(implied_special - aged_no_exemption, 0)
            min_aged_waivers = needed_waivers
            force_all_aged = (aged_with_exemption > 0) & (
                needed_waivers >= aged_with_exemption
            )
            forced_waive_65_special = (
                head_or_spouse & aged & has_exemption & force_all_aged
            )
            default_claims = default_claims & ~forced_waive_65_special

        joint_fixed = agi_joint_supplied or any(
            has_input_for_period(sim, v, period) for v in _JOINT_FIXED_VARS
        )
        taxable_joint_supplied = has_input_for_period(
            sim, "ar_taxable_income_joint", period
        )
        sep_fixed = any(
            has_input_for_period(sim, v, period) for v in _SEPARATE_FIXED_VARS
        )
        # Block optimization only when every filing path available to the tax
        # unit is fixed (or when the person is already forced to waive).
        has_unfixed_joint = can_use_joint_person & (not joint_fixed)
        has_unfixed_sep = can_use_sep_person & (not sep_fixed)
        blocked_person = forced_waive_65_special | ~(
            has_unfixed_joint | has_unfixed_sep
        )
        in_ar = person.household("state_code", period) == StateCode.AR
        candidate = in_ar & head_or_spouse & has_exemption & ~blocked_person

        if not np.any(candidate):
            return default_claims

        is_head = person("is_tax_unit_head", period)
        slot_a = candidate & is_head
        slot_b = candidate & ~is_head
        gross_indiv = person("ar_gross_income_indiv", period)
        age_person = person("age", period)
        person_idx = np.arange(person.count, dtype=int)

        def eval_branch(claims_mask, tag):
            reserved = set(sim._get_visible_branch_names()) | set(sim.branches)
            suffix = 0
            branch_name = f"__ar_ret_opt_{tag}"
            while branch_name in reserved:
                suffix += 1
                branch_name = f"__ar_ret_opt_{tag}_{suffix}"
            branch = get_override_branch(
                sim,
                branch_name,
                period,
                {
                    "ar_claims_retirement_or_disability_benefits_exemption_person": claims_mask
                },
                inherit_calculated=False,
            )
            try:
                tax = tax_unit.project(branch.calculate("ar_income_tax", period))
                uses_low_income = (
                    tax_unit.project(
                        branch.calculate("ar_uses_low_income_tax_tables", period)
                    )
                    if taxable_joint_supplied
                    else None
                )
                files_sep = (
                    tax_unit.project(branch.calculate("ar_files_separately", period))
                    if (sep_fixed and not joint_fixed)
                    else None
                )
                return tax, uses_low_income, files_sep
            finally:
                sim.branches.pop(branch_name, None)

        def is_valid_waiver_choice(claims_mask, uses_low_income, files_sep, is_default):
            # Enforce minimum aged waivers implied by supplied personal credits.
            waived_aged = tax_unit.sum(
                head_or_spouse & aged & has_exemption & ~claims_mask
            ).astype(int)
            valid = waived_aged >= min_aged_waivers
            if is_default:
                return valid
            # When ar_taxable_income_joint is fixed, regular joint tax cannot
            # increase on waiver; only permit waiving when it unlocks the Low
            # Income Tax Table (which reads ar_agi_joint) or files separately,
            # or when required by min_aged_waivers.
            if taxable_joint_supplied and uses_low_income is not None:
                valid = valid & (
                    uses_low_income
                    | (min_aged_waivers > 0)
                    | tax_unit.any(has_unfixed_sep)
                )
            # When separate-path inputs (e.g. ar_agi_indiv) are fixed but joint
            # is unfixed, do not let a waiver win through the fixed separate path.
            if sep_fixed and not joint_fixed and files_sep is not None:
                valid = valid & (~files_sep | (min_aged_waivers > 0))
            return valid

        tol = 1e-3

        def eval_choice(claims_mask, tag, is_default=False):
            tax, uses_li, files_sep = eval_branch(claims_mask, tag)
            valid = is_valid_waiver_choice(claims_mask, uses_li, files_sep, is_default)
            return where(valid, tax, np.inf)

        keep_claims = default_claims.copy()
        keep_tax = eval_choice(keep_claims, "keep_both", is_default=True)

        waive_a_claims = default_claims & ~slot_a
        waive_b_claims = default_claims & ~slot_b
        waive_both_claims = default_claims & ~(slot_a | slot_b)

        has_a = np.any(slot_a)
        has_b = np.any(slot_b)
        has_both = np.any(tax_unit.any(slot_a) & tax_unit.any(slot_b))

        waive_a_tax = (
            eval_choice(waive_a_claims, "waive_head")
            if has_a
            else np.full(person.count, np.inf)
        )
        waive_b_tax = (
            eval_choice(waive_b_claims, "waive_spouse")
            if has_b
            else np.full(person.count, np.inf)
        )
        waive_both_tax = (
            eval_choice(waive_both_claims, "waive_both")
            if has_both
            else np.full(person.count, np.inf)
        )

        # Symmetric, head/spouse-label-independent tie-breaker between waiving
        # slot_a vs slot_b when both produce equal tax: prefer waiving the
        # spouse with smaller potential_exemption, then smaller
        # ar_gross_income_indiv, then older age, then smaller person array index.
        ex_a = tax_unit.sum(where(slot_a, potential_exemption, 0.0))
        ex_b = tax_unit.sum(where(slot_b, potential_exemption, 0.0))
        inc_a = tax_unit.sum(where(slot_a, gross_indiv, 0.0))
        inc_b = tax_unit.sum(where(slot_b, gross_indiv, 0.0))
        age_a = tax_unit.sum(where(slot_a, age_person, 0.0))
        age_b = tax_unit.sum(where(slot_b, age_person, 0.0))
        idx_a = tax_unit.sum(where(slot_a, person_idx, 0))
        idx_b = tax_unit.sum(where(slot_b, person_idx, 0))

        a_preferred_on_tie = where(
            np.abs(ex_a - ex_b) > 1e-6,
            ex_a < ex_b,
            where(
                np.abs(inc_a - inc_b) > 1e-6,
                inc_a < inc_b,
                where(
                    np.abs(age_a - age_b) > 1e-6,
                    age_a > age_b,
                    idx_a < idx_b,
                ),
            ),
        )
        pick_a_over_b = where(
            np.abs(waive_a_tax - waive_b_tax) <= tol,
            a_preferred_on_tie,
            waive_a_tax < waive_b_tax,
        )
        best_single_tax = where(pick_a_over_b, waive_a_tax, waive_b_tax)
        best_single_claims = where(pick_a_over_b, waive_a_claims, waive_b_claims)

        # Evaluate keeping the exemption first so ties keep the exemption
        # (unless keep_both is disallowed by min_aged_waivers -> np.inf).
        best_tax = keep_tax
        best_claims = keep_claims

        single_better = best_single_tax < best_tax - tol
        best_tax = where(single_better, best_single_tax, best_tax)
        best_claims = where(single_better, best_single_claims, best_claims)

        both_better = waive_both_tax < best_tax - tol
        best_claims = where(both_better, waive_both_claims, best_claims)

        return best_claims
