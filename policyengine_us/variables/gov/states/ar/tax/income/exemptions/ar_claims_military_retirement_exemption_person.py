from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_FINAL_FIXED_VARS = (
    "ar_income_tax_before_refundable_credits",
    "ar_income_tax",
)
_PRE_CREDIT_UNIT_VAR = "ar_income_tax_before_non_refundable_credits_unit"
_PRE_CREDIT_JOINT_VAR = "ar_income_tax_before_non_refundable_credits_joint"
_PRE_CREDIT_INDIV_VAR = "ar_income_tax_before_non_refundable_credits_indiv"


class ar_claims_military_retirement_exemption_person(Variable):
    value_type = bool
    entity = Person
    label = "Person claims the Arkansas military retirement exemption"
    documentation = (
        "Whether an Arkansas head or spouse claims the full military "
        "retirement exemption under A.C.A. § 26-51-307(e)-(f) (Act 141 of "
        "2017 and Act 358 of 2023) rather than electing the civilian-only "
        "retirement exemption or waiving both exemptions for Low Income Tax "
        "Tables under § 26-51-301(h)."
    )
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-301/",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-307/",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2017R/Public/ACT141.pdf#page=5",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2023R/Public/ACT358.pdf",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        p_ret = parameters(
            period
        ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
        mil_ret = person("ar_military_retirement_income_person", period)
        has_mil_ret = mil_ret > 0
        if not np.any(has_mil_ret):
            return has_mil_ret
        if not p_ret.military_retirement_fully_exempt:
            # Before 2018, military retirement shared the $6,000 retirement
            # exemption; waiving the shared exemption waives military too.
            return has_mil_ret & person(
                "ar_claims_retirement_or_disability_benefits_exemption_person",
                period,
            )

        allows_remaining = p_ret.military_retirement_allows_remaining_cap
        sim = person.simulation

        # Under 2018-2022 Act 141 §3(f), an explicit civilian retirement claim
        # precludes claiming the military retirement exemption for that person.
        # Apply this statutory constraint before amount-based inference so equal
        # civilian and military retirement amounts cannot set both flags true.
        if not allows_remaining and has_input_for_period(
            sim,
            "ar_claims_retirement_or_disability_benefits_exemption_person",
            period,
        ):
            explicit_civ = person(
                "ar_claims_retirement_or_disability_benefits_exemption_person",
                period,
            )
            has_mil_ret = has_mil_ret & ~explicit_civ
            if not np.any(has_mil_ret):
                return has_mil_ret

        if has_input_for_period(
            sim,
            "ar_capped_retirement_or_disability_benefits_exemption_person",
            period,
        ):
            capped = person(
                "ar_capped_retirement_or_disability_benefits_exemption_person",
                period,
            )
            if allows_remaining:
                civ_elig = person(
                    "ar_retirement_or_disability_benefits_exemption_person", period
                )
                civ_only = min_(civ_elig, p_ret.cap)
                both_amt = mil_ret + min_(civ_elig, max_(p_ret.cap - mil_ret, 0))
                err_mil = min_(np.abs(capped - mil_ret), np.abs(capped - both_amt))
                err_no_mil = min_(np.abs(capped), np.abs(capped - civ_only))
                return has_mil_ret & where(
                    np.abs(err_mil - err_no_mil) <= 1e-3,
                    capped >= mil_ret - 1e-3,
                    err_mil < err_no_mil,
                )
            return has_mil_ret & (np.abs(capped - mil_ret) <= 1e-3)

        if has_input_for_period(sim, "ar_exemptions", period):
            non_ret = person("us_govt_interest_person", period) + person(
                "ar_other_subtractions", period
            )
            supplied_ret = person("ar_exemptions", period) - non_ret
            if allows_remaining:
                civ_elig = person(
                    "ar_retirement_or_disability_benefits_exemption_person", period
                )
                civ_only = min_(civ_elig, p_ret.cap)
                both_amt = mil_ret + min_(civ_elig, max_(p_ret.cap - mil_ret, 0))
                err_mil = min_(
                    np.abs(supplied_ret - mil_ret),
                    np.abs(supplied_ret - both_amt),
                )
                err_no_mil = min_(np.abs(supplied_ret), np.abs(supplied_ret - civ_only))
                return has_mil_ret & where(
                    np.abs(err_mil - err_no_mil) <= 1e-3,
                    supplied_ret >= mil_ret - 1e-3,
                    err_mil < err_no_mil,
                )
            return has_mil_ret & (np.abs(supplied_ret - mil_ret) <= 1e-3)

        if any(has_input_for_period(sim, v, period) for v in _FINAL_FIXED_VARS):
            return has_mil_ret

        tax_unit = person.tax_unit
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_dependent = person("is_tax_unit_dependent", period)
        in_ar = person.household("state_code", period) == StateCode.AR
        candidate = in_ar & head_or_spouse & has_mil_ret
        if not np.any(candidate):
            return has_mil_ret

        is_head = person("is_tax_unit_head", period)
        slot_a = candidate & is_head
        slot_b = candidate & ~is_head

        agi_joint_supplied = has_input_for_period(sim, "ar_agi_joint", period)
        agi_indiv_supplied = has_input_for_period(sim, "ar_agi_indiv", period)
        taxable_joint_supplied = has_input_for_period(
            sim, "ar_taxable_income_joint", period
        )
        taxable_indiv_supplied = has_input_for_period(
            sim, "ar_taxable_income_indiv", period
        )
        net_ti_joint_supplied = has_input_for_period(
            sim, "ar_net_taxable_income_joint", period
        )
        pre_unit_supplied = has_input_for_period(sim, _PRE_CREDIT_UNIT_VAR, period)
        pre_joint_supplied = has_input_for_period(sim, _PRE_CREDIT_JOINT_VAR, period)
        pre_indiv_supplied = has_input_for_period(sim, _PRE_CREDIT_INDIV_VAR, period)

        check_ti_joint = taxable_joint_supplied and not agi_joint_supplied
        check_ti_indiv = taxable_indiv_supplied and not agi_indiv_supplied
        check_net_ti_joint = net_ti_joint_supplied and not agi_joint_supplied
        need_files_sep = (
            agi_joint_supplied
            or agi_indiv_supplied
            or check_ti_joint
            or check_ti_indiv
            or check_net_ti_joint
            or pre_unit_supplied
            or pre_joint_supplied
            or pre_indiv_supplied
        )

        mil_pay = (
            max_(person("military_service_income", period), 0)
            if (agi_joint_supplied or agi_indiv_supplied)
            else None
        )
        supplied_agi_j = person("ar_agi_joint", period) if agi_joint_supplied else None
        supplied_agi_j_unit = (
            tax_unit.sum(supplied_agi_j) if agi_joint_supplied else None
        )
        supplied_agi_i = person("ar_agi_indiv", period) if agi_indiv_supplied else None
        supplied_ti_j = (
            tax_unit.sum(person("ar_taxable_income_joint", period))
            if check_ti_joint
            else None
        )
        supplied_ti_i = (
            person("ar_taxable_income_indiv", period) if check_ti_indiv else None
        )
        supplied_net_j = (
            tax_unit.sum(person("ar_net_taxable_income_joint", period))
            if check_net_ti_joint
            else None
        )
        supplied_pre_unit = (
            tax_unit(_PRE_CREDIT_UNIT_VAR, period) if pre_unit_supplied else None
        )
        supplied_pre_joint = (
            tax_unit.sum(person(_PRE_CREDIT_JOINT_VAR, period))
            if pre_joint_supplied
            else None
        )
        supplied_pre_indiv = (
            person(_PRE_CREDIT_INDIV_VAR, period) if pre_indiv_supplied else None
        )

        # When ar_claims_military_service_income_exemption is not already
        # overridden, resolve and pin the per-person active-duty military pay
        # election first so active-duty and retirement optimizers select from
        # one compatible combination.
        pin_mil_svc = False
        claims_mil_svc = None
        if not has_input_for_period(
            sim, "ar_claims_military_service_income_exemption", period
        ) and np.any(~is_dependent & (person("military_service_income", period) > 0)):
            pin_mil_svc = True
            claims_mil_svc = person(
                "ar_claims_military_service_income_exemption", period
            )

        def eval_branch(claims_mask, tag, include_gross_indiv=False):
            reserved = set(sim._get_visible_branch_names()) | set(sim.branches)
            suffix = 0
            branch_name = f"__ar_mil_ret_opt_{tag}"
            while branch_name in reserved:
                suffix += 1
                branch_name = f"__ar_mil_ret_opt_{tag}_{suffix}"
            branch_overrides = {
                "ar_claims_military_retirement_exemption_person": claims_mask
            }
            if pin_mil_svc:
                branch_overrides["ar_claims_military_service_income_exemption"] = (
                    claims_mil_svc
                )
            branch = get_override_branch(
                sim,
                branch_name,
                period,
                branch_overrides,
                inherit_calculated=False,
            )
            try:
                tax = tax_unit.project(branch.calculate("ar_income_tax", period))
                files_sep = (
                    tax_unit.project(branch.calculate("ar_files_separately", period))
                    if need_files_sep
                    else None
                )
                uses_li = (
                    tax_unit.project(
                        branch.calculate("ar_uses_low_income_tax_tables", period)
                    )
                    if (check_ti_joint or check_net_ti_joint)
                    else None
                )
                b_gross_i = (
                    branch.calculate("ar_gross_income_indiv", period)
                    if (agi_indiv_supplied or include_gross_indiv)
                    else None
                )
                err_agi_jp = None
                err_agi_ju = None
                if agi_joint_supplied:
                    b_gross_j = branch.calculate("ar_gross_income_joint", period)
                    b_exempt = branch.calculate("ar_exemptions", period)
                    b_claims_mil = branch.calculate(
                        "ar_claims_military_service_income_exemption", period
                    )
                    waived_mil = where(b_claims_mil, 0, mil_pay)
                    calc_agi_j = where(
                        is_dependent, 0, b_gross_j + waived_mil - b_exempt
                    )
                    err_agi_jp = tax_unit.sum(
                        where(
                            head_or_spouse,
                            np.abs(calc_agi_j - supplied_agi_j),
                            0.0,
                        )
                    )
                    err_agi_ju = np.abs(tax_unit.sum(calc_agi_j) - supplied_agi_j_unit)
                err_agi_i = None
                if agi_indiv_supplied:
                    b_exempt_i = branch.calculate("ar_exemptions", period)
                    b_claims_mil_i = branch.calculate(
                        "ar_claims_military_service_income_exemption", period
                    )
                    waived_mil_i = where(b_claims_mil_i, 0, mil_pay)
                    calc_agi_i = where(
                        is_dependent,
                        0,
                        max_(b_gross_i + waived_mil_i - b_exempt_i, 0),
                    )
                    err_agi_i = tax_unit.sum(
                        where(
                            head_or_spouse,
                            np.abs(calc_agi_i - supplied_agi_i),
                            0.0,
                        )
                    )
                err_ti_j = None
                if check_ti_joint:
                    b_agi_j = branch.calculate("ar_agi_joint", period)
                    b_ded_j = branch.calculate("ar_deduction_joint", period)
                    calc_ti_j = max_(tax_unit.sum(b_agi_j) - tax_unit.sum(b_ded_j), 0)
                    err_ti_j = np.abs(calc_ti_j - supplied_ti_j)
                err_ti_i = None
                if check_ti_indiv:
                    b_agi_i = branch.calculate("ar_agi_indiv", period)
                    b_ded_i = branch.calculate("ar_deduction_indiv", period)
                    calc_ti_i = max_(b_agi_i - b_ded_i, 0)
                    err_ti_i = tax_unit.sum(
                        where(head_or_spouse, np.abs(calc_ti_i - supplied_ti_i), 0.0)
                    )
                err_net_j = None
                if check_net_ti_joint:
                    b_agi_j2 = branch.calculate("ar_agi_joint", period)
                    b_ded_j2 = branch.calculate("ar_deduction_joint", period)
                    calc_net_j = where(
                        uses_li,
                        max_(tax_unit.sum(b_agi_j2), 0),
                        max_(tax_unit.sum(b_agi_j2) - tax_unit.sum(b_ded_j2), 0),
                    )
                    err_net_j = np.abs(calc_net_j - supplied_net_j)
                err_pre_unit = None
                err_pre_joint = None
                err_pre_indiv = None
                if pre_unit_supplied or pre_joint_supplied or pre_indiv_supplied:
                    p_main = parameters(period).gov.states.ar.tax.income.rates.main
                    calc_pj = None
                    calc_pi = None
                    if pre_joint_supplied or pre_unit_supplied:
                        pj_var = sim.tax_benefit_system.variables[_PRE_CREDIT_JOINT_VAR]
                        calc_pj = pj_var.get_formula(period)(
                            branch.person, period, parameters
                        )
                    if pre_indiv_supplied or pre_unit_supplied:
                        from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
                            ar_regular_income_tax,
                        )

                        ti_i = branch.calculate("ar_taxable_income_indiv", period)
                        calc_pi = max_(ar_regular_income_tax(ti_i, p_main), 0)
                    if pre_unit_supplied:
                        calc_pu = where(
                            files_sep, tax_unit.sum(calc_pi), tax_unit.sum(calc_pj)
                        )
                        err_pre_unit = np.abs(calc_pu - supplied_pre_unit)
                    if pre_joint_supplied:
                        err_pre_joint = np.abs(
                            tax_unit.sum(calc_pj) - supplied_pre_joint
                        )
                    if pre_indiv_supplied:
                        err_pre_indiv = tax_unit.sum(
                            where(
                                head_or_spouse,
                                np.abs(calc_pi - supplied_pre_indiv),
                                0.0,
                            )
                        )
                return (
                    tax,
                    files_sep,
                    uses_li,
                    err_agi_jp,
                    err_agi_ju,
                    err_agi_i,
                    err_ti_j,
                    err_ti_i,
                    err_net_j,
                    err_pre_unit,
                    err_pre_joint,
                    err_pre_indiv,
                    b_gross_i,
                )
            finally:
                sim.branches.pop(branch_name, None)

        if allows_remaining:
            default_mil = has_mil_ret.copy()
        else:
            civilian_exempt = min_(
                person("ar_retirement_or_disability_benefits_exemption_person", period),
                p_ret.cap,
            )
            default_mil = has_mil_ret & (mil_ret >= civilian_exempt)

        keep_claims = default_mil.copy()
        flip_a_claims = default_mil ^ slot_a
        flip_b_claims = default_mil ^ slot_b
        flip_both_claims = default_mil ^ (slot_a | slot_b)

        keep_res = eval_branch(keep_claims, "keep", include_gross_indiv=True)
        if np.any(slot_a):
            flip_a_res = eval_branch(flip_a_claims, "flip_a")
        else:
            flip_a_res = None
        if np.any(slot_b):
            flip_b_res = eval_branch(flip_b_claims, "flip_b")
        else:
            flip_b_res = None
        if np.any(tax_unit.any(slot_a) & tax_unit.any(slot_b)):
            flip_both_res = eval_branch(flip_both_claims, "flip_both")
        else:
            flip_both_res = None

        all_results = [
            r
            for r in (keep_res, flip_a_res, flip_b_res, flip_both_res)
            if r is not None
        ]

        def _min_err(idx):
            if all_results[0][idx] is None:
                return None
            m = all_results[0][idx].copy()
            for r in all_results[1:]:
                m = np.minimum(m, r[idx])
            return m

        min_err_agi_jp = _min_err(3)
        min_err_agi_ju = _min_err(4)
        min_err_agi_i = _min_err(5)
        min_err_ti_j = _min_err(6)
        min_err_ti_i = _min_err(7)
        min_err_net_j = _min_err(8)
        min_err_pu = _min_err(9)
        min_err_pj = _min_err(10)
        min_err_pi = _min_err(11)

        def score_choice(res, is_default=False):
            if res is None:
                return np.full(person.count, np.inf)
            (
                tax,
                files_sep,
                uses_li,
                err_agi_jp,
                err_agi_ju,
                err_agi_i,
                err_ti_j,
                err_ti_i,
                err_net_j,
                err_pu,
                err_pj,
                err_pi,
                _b_gross_i,
            ) = res
            valid = np.ones(person.count, dtype=bool)
            if agi_joint_supplied:
                use_per_person = min_err_agi_jp <= 1e-2
                err_j = where(use_per_person, err_agi_jp, err_agi_ju)
                min_j = where(use_per_person, min_err_agi_jp, min_err_agi_ju)
                matches_j = where(min_j <= 1.0, err_j <= min_j + 1e-2, is_default)
                valid = valid & (files_sep | matches_j)
            if agi_indiv_supplied:
                matches_i = where(
                    min_err_agi_i <= 1.0,
                    err_agi_i <= min_err_agi_i + 1e-2,
                    is_default,
                )
                valid = valid & (~files_sep | matches_i)
            if check_ti_joint:
                on_fixed_reg_j = ~files_sep & ~uses_li
                matches_ti_j = where(
                    min_err_ti_j <= 1.0,
                    err_ti_j <= min_err_ti_j + 1e-2,
                    is_default,
                )
                valid = valid & (~on_fixed_reg_j | matches_ti_j)
            if check_ti_indiv:
                matches_ti_i = where(
                    min_err_ti_i <= 1.0,
                    err_ti_i <= min_err_ti_i + 1e-2,
                    is_default,
                )
                valid = valid & (~files_sep | matches_ti_i)
            if check_net_ti_joint:
                matches_net_j = where(
                    min_err_net_j <= 1.0,
                    err_net_j <= min_err_net_j + 1e-2,
                    is_default,
                )
                valid = valid & (files_sep | matches_net_j)
            if pre_unit_supplied:
                matches_pu = where(
                    min_err_pu <= 1.0,
                    err_pu <= min_err_pu + 1e-2,
                    is_default,
                )
                valid = valid & matches_pu
            if pre_joint_supplied:
                matches_pj = where(
                    min_err_pj <= 1.0,
                    err_pj <= min_err_pj + 1e-2,
                    is_default,
                )
                valid = valid & (files_sep | matches_pj)
            if pre_indiv_supplied:
                matches_pi = where(
                    min_err_pi <= 1.0,
                    err_pi <= min_err_pi + 1e-2,
                    is_default,
                )
                valid = valid & (~files_sep | matches_pi)
            return where(valid, tax, np.inf)

        keep_tax = score_choice(keep_res, is_default=True)
        flip_a_tax = score_choice(flip_a_res)
        flip_b_tax = score_choice(flip_b_res)
        flip_both_tax = score_choice(flip_both_res)

        tol = 1e-3
        age_person = person("age", period)
        person_idx = np.arange(person.count, dtype=int)
        mr_a = tax_unit.sum(where(slot_a, mil_ret, 0.0))
        mr_b = tax_unit.sum(where(slot_b, mil_ret, 0.0))
        keep_gross_indiv = keep_res[12]
        inc_a = tax_unit.sum(where(slot_a, keep_gross_indiv, 0.0))
        inc_b = tax_unit.sum(where(slot_b, keep_gross_indiv, 0.0))
        age_a = tax_unit.sum(where(slot_a, age_person, 0.0))
        age_b = tax_unit.sum(where(slot_b, age_person, 0.0))
        idx_a = tax_unit.sum(where(slot_a, person_idx, 0))
        idx_b = tax_unit.sum(where(slot_b, person_idx, 0))
        a_pref = where(
            np.abs(mr_a - mr_b) > 1e-6,
            mr_a < mr_b,
            where(
                np.abs(inc_a - inc_b) > 1e-6,
                inc_a < inc_b,
                where(np.abs(age_a - age_b) > 1e-6, age_a > age_b, idx_a < idx_b),
            ),
        )
        both_fin = np.isfinite(flip_a_tax) & np.isfinite(flip_b_tax)
        safe_a = where(both_fin, flip_a_tax, 0.0)
        safe_b = where(both_fin, flip_b_tax, 0.0)
        pick_a = where(
            both_fin & (np.abs(safe_a - safe_b) <= tol),
            a_pref,
            flip_a_tax < flip_b_tax,
        )
        best_single_tax = where(pick_a, flip_a_tax, flip_b_tax)
        best_single_claims = where(pick_a, flip_a_claims, flip_b_claims)

        best_tax = keep_tax
        best_claims = keep_claims
        single_better = best_single_tax < best_tax - tol
        best_tax = where(single_better, best_single_tax, best_tax)
        best_claims = where(single_better, best_single_claims, best_claims)
        both_better = flip_both_tax < best_tax - tol
        return where(both_better, flip_both_claims, best_claims)
