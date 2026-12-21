from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_FINAL_FIXED_VARS = (
    "ar_income_tax_before_refundable_credits",
    "ar_income_tax",
)

_PRE_CREDIT_UNIT_VAR = "ar_income_tax_before_non_refundable_credits_unit"
_PRE_CREDIT_JOINT_VAR = "ar_income_tax_before_non_refundable_credits_joint"
_PRE_CREDIT_INDIV_VAR = "ar_income_tax_before_non_refundable_credits_indiv"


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
        act_358_mode = (
            p_retirement.military_retirement_fully_exempt
            and p_retirement.military_retirement_allows_remaining_cap
        )
        act_141_choice = (
            p_retirement.military_retirement_fully_exempt
            and not p_retirement.military_retirement_allows_remaining_cap
        )
        claims_mil_ret = (
            person("ar_claims_military_retirement_exemption_person", period)
            if p_retirement.military_retirement_fully_exempt
            else np.zeros(person.count, dtype=bool)
        )
        eff_mil_ret = (
            where(claims_mil_ret, military_retirement, 0)
            if p_retirement.military_retirement_fully_exempt
            else military_retirement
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
                    return capped > eff_mil_ret
                return (capped > 0) & (np.abs(capped - eff_mil_ret) > 1e-3)
            return capped > 0

        if p_retirement.military_retirement_fully_exempt:
            if p_retirement.military_retirement_allows_remaining_cap:
                remaining_cap = max_(p_retirement.cap - eff_mil_ret, 0)
                potential_exemption = min_(eligible_pension, remaining_cap)
            else:
                # Under 2018-2022 Act 141 §3(f), claiming the military
                # retirement exemption precludes claiming the civilian
                # retirement exemption for that person.
                civilian_exempt = min_(eligible_pension, p_retirement.cap)
                potential_exemption = where(
                    claims_mil_ret & (military_retirement > 0),
                    0,
                    civilian_exempt,
                )
        else:
            potential_exemption = min_(
                eligible_pension + military_retirement, p_retirement.cap
            )

        has_exemption = potential_exemption > 0
        # Under 2018-2022 Act 141 §3, when military retirement is already
        # elected (claims_mil_ret=True), civilian retirement is mutually
        # exclusive and cannot be combined or substituted on top of it.
        civilian_exempt_act141 = min_(eligible_pension, p_retirement.cap)
        has_smaller_civilian_option = np.zeros(person.count, dtype=bool)
        is_opt_candidate = has_exemption

        # Non-retirement exemptions/adjustments in ar_exemptions.
        non_retirement_exempt = person("us_govt_interest_person", period) + person(
            "ar_other_subtractions", period
        )
        # Always-exempt components of ar_exemptions (excluding the optional
        # subsection (a) retirement exemption).
        always_exempt = non_retirement_exempt + where(
            p_retirement.military_retirement_fully_exempt,
            eff_mil_ret,
            0,
        )

        # If ar_exemptions was supplied directly, infer whether the supplied
        # total includes the optional subsection (a) retirement exemption
        # rather than assuming it was claimed (e.g. ar_exemptions=0 means waived,
        # and supplied ar_exemptions > always_exempt implies a retirement claim
        # even when underlying pension inputs were omitted).
        if has_input_for_period(sim, "ar_exemptions", period):
            supplied_exempt = person("ar_exemptions", period)
            if act_141_choice:
                supplied_ret = supplied_exempt - non_retirement_exempt
                return (
                    ~(claims_mil_ret & (military_retirement > 0))
                    & (supplied_ret > 1e-3)
                    & (np.abs(supplied_ret - eff_mil_ret) > 1e-3)
                )
            return supplied_exempt > always_exempt + 1e-3

        # Final post-credit tax inputs cannot reflect pre-credit optimization.
        tax_unit = person.tax_unit
        if any(has_input_for_period(sim, v, period) for v in _FINAL_FIXED_VARS):
            return has_exemption

        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        married_person = (filing_status == statuses.JOINT) | (
            filing_status == statuses.SEPARATE
        )
        files_sep_overridden = has_input_for_period(sim, "ar_files_separately", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_dependent = person("is_tax_unit_dependent", period)
        gross_indiv = person("ar_gross_income_indiv", period)

        min_ret_exempt = where(
            act_141_choice
            & (eligible_pension > 0)
            & ~(claims_mil_ret & (military_retirement > 0)),
            min_(eff_mil_ret, civilian_exempt_act141),
            where(
                p_retirement.military_retirement_fully_exempt,
                eff_mil_ret,
                0,
            ),
        )
        line_23_min_exempt = person("us_govt_interest_person", period) + min_ret_exempt
        max_possible_total_income = (
            gross_indiv
            + max_(person("military_service_income", period), 0)
            - line_23_min_exempt
        )
        spouse_has_loss = tax_unit.any(head_or_spouse & (max_possible_total_income < 0))
        if files_sep_overridden:
            forced_sep = tax_unit("ar_files_separately", period)
            can_use_joint_person = ~forced_sep
            can_use_sep_person = forced_sep
        else:
            can_use_joint_person = np.ones_like(married_person, dtype=bool)
            can_use_sep_person = married_person & ~spouse_has_loss

        # Under Act 141 §3(f), when military retirement is already claimed
        # (claims_mil_ret & (military_retirement > 0)), potential_exemption is
        # 0 and has_exemption is False, so civilian inference is barred.
        exempt_if_false = always_exempt
        exempt_if_true = always_exempt + potential_exemption
        can_infer = has_exemption

        default_claims = has_exemption.copy()
        agi_joint_supplied = has_input_for_period(sim, "ar_agi_joint", period)
        agi_indiv_supplied = has_input_for_period(sim, "ar_agi_indiv", period)
        lumped_agi_ambiguous = np.zeros(person.count, dtype=bool)
        lumped_unit_err_fn = None
        min_lumped_err = None

        # If ar_agi_joint was supplied directly, infer whether the supplied AGI
        # reflects a claimed or waived retirement exemption (including 2018-2022
        # Act 141 §3 smaller-civilian elections and equal pension/military-pay ties).
        if agi_joint_supplied:
            supplied_agi = person("ar_agi_joint", period)
            gross_j = person("ar_gross_income_joint", period)
            mil_pay = max_(person("military_service_income", period), 0)

            agi_false_mil_keep = where(is_dependent, 0, gross_j - exempt_if_false)
            agi_true_mil_keep = where(is_dependent, 0, gross_j - exempt_if_true)
            agi_false_mil_waive = where(is_dependent, 0, agi_false_mil_keep + mil_pay)
            agi_true_mil_waive = where(is_dependent, 0, agi_true_mil_keep + mil_pay)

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
                inferred_claim = can_infer & (err_true + 1e-3 < err_false)
                per_person_exact = tax_unit.all(
                    ~head_or_spouse | (min_(err_false, err_true) <= 1e-2)
                )
            else:
                # ar_claims_military_service_income_exemption is tax-unit-wide,
                # so evaluate per-person exactness under one consistent military
                # pay election (keep or waive) across all members of the unit.
                err_ft = np.abs(supplied_agi - agi_false_mil_keep)
                err_ff = np.abs(supplied_agi - agi_false_mil_waive)
                err_tt = np.abs(supplied_agi - agi_true_mil_keep)
                err_tf = np.abs(supplied_agi - agi_true_mil_waive)
                exact_keep = tax_unit.all(
                    ~head_or_spouse | (min_(err_ft, err_tt) <= 1e-2)
                )
                exact_waive = tax_unit.all(
                    ~head_or_spouse | (min_(err_ff, err_tf) <= 1e-2)
                )
                claim_keep = can_infer & (err_tt + 1e-3 < err_ft)
                claim_waive = can_infer & (err_tf + 1e-3 < err_ff)
                inferred_claim = where(exact_keep, claim_keep, claim_waive)
                per_person_exact = exact_keep | exact_waive
            if not np.all(per_person_exact):
                is_head_inf = person("is_tax_unit_head", period)
                inf_a = head_or_spouse & can_infer & is_head_inf
                inf_b = head_or_spouse & can_infer & ~is_head_inf
                supplied_unit = tax_unit.sum(supplied_agi)
                mil_supplied_inf = has_input_for_period(
                    sim, "ar_claims_military_service_income_exemption", period
                )
                claims_mil_inf = (
                    tax_unit("ar_claims_military_service_income_exemption", period)
                    if mil_supplied_inf
                    else None
                )

                def _unit_err(mask):
                    pred_keep = tax_unit.sum(
                        where(mask, agi_true_mil_keep, agi_false_mil_keep)
                    )
                    pred_waive = tax_unit.sum(
                        where(mask, agi_true_mil_waive, agi_false_mil_waive)
                    )
                    if mil_supplied_inf:
                        pred = where(claims_mil_inf, pred_keep, pred_waive)
                        return np.abs(supplied_unit - pred)
                    return min_(
                        np.abs(supplied_unit - pred_keep),
                        np.abs(supplied_unit - pred_waive),
                    )

                m_keep = default_claims
                m_a = default_claims ^ inf_a
                m_b = default_claims ^ inf_b
                m_both = default_claims ^ (inf_a | inf_b)
                e_keep = _unit_err(m_keep)
                e_a = _unit_err(m_a)
                e_b = _unit_err(m_b)
                e_both = _unit_err(m_both)

                has_a_inf = tax_unit.any(inf_a)
                has_b_inf = tax_unit.any(inf_b)
                e_a_eff = where(has_a_inf, e_a, np.inf)
                e_b_eff = where(has_b_inf, e_b, np.inf)
                e_both_eff = where(has_a_inf & has_b_inf, e_both, np.inf)
                min_lumped_err = np.minimum(
                    np.minimum(e_keep, e_a_eff),
                    np.minimum(e_b_eff, e_both_eff),
                )
                tied_count = (
                    (e_keep <= min_lumped_err + 1e-2).astype(int)
                    + (has_a_inf & (e_a_eff <= min_lumped_err + 1e-2)).astype(int)
                    + (has_b_inf & (e_b_eff <= min_lumped_err + 1e-2)).astype(int)
                    + (
                        has_a_inf & has_b_inf & (e_both_eff <= min_lumped_err + 1e-2)
                    ).astype(int)
                )
                lumped_agi_ambiguous = (~per_person_exact) & (tied_count >= 2)
                lumped_unit_err_fn = _unit_err

                ex_delta_inf = where(
                    has_smaller_civilian_option,
                    eff_mil_ret - civilian_exempt_act141,
                    potential_exemption,
                )
                age_inf = person("age", period)
                pidx_inf = np.arange(person.count, dtype=int)
                exa = tax_unit.sum(where(inf_a, ex_delta_inf, 0.0))
                exb = tax_unit.sum(where(inf_b, ex_delta_inf, 0.0))
                inca = tax_unit.sum(where(inf_a, gross_indiv, 0.0))
                incb = tax_unit.sum(where(inf_b, gross_indiv, 0.0))
                agea = tax_unit.sum(where(inf_a, age_inf, 0.0))
                ageb = tax_unit.sum(where(inf_b, age_inf, 0.0))
                idxa = tax_unit.sum(where(inf_a, pidx_inf, 0))
                idxb = tax_unit.sum(where(inf_b, pidx_inf, 0))
                a_pref_inf = where(
                    np.abs(exa - exb) > 1e-6,
                    exa < exb,
                    where(
                        np.abs(inca - incb) > 1e-6,
                        inca < incb,
                        where(np.abs(agea - ageb) > 1e-6, agea > ageb, idxa < idxb),
                    ),
                )
                pick_a_inf = where(np.abs(e_a - e_b) <= 1e-3, a_pref_inf, e_a < e_b)
                best_single_e = where(pick_a_inf, e_a, e_b)
                best_single_m = where(pick_a_inf, m_a, m_b)

                best_unit_err = e_keep
                best_unit_claims = m_keep
                s_better = best_single_e + 1e-3 < best_unit_err
                best_unit_err = where(s_better, best_single_e, best_unit_err)
                best_unit_claims = where(s_better, best_single_m, best_unit_claims)
                b_better = e_both + 1e-3 < best_unit_err
                best_unit_claims = where(b_better, m_both, best_unit_claims)
                inferred_claim = where(
                    per_person_exact, inferred_claim, best_unit_claims
                )

            default_claims = where(
                can_use_joint_person & can_infer,
                inferred_claim,
                default_claims,
            )

        # When ar_agi_joint is not supplied, resolve the tax-unit active-duty
        # military pay election once so individual AGI inference and branch
        # optimization stay consistent with the active-duty optimizer.
        mil_pay_raw = max_(person("military_service_income", period), 0)
        pin_mil_svc = (not agi_joint_supplied) and np.any(
            ~is_dependent & (mil_pay_raw > 0)
        )
        claims_mil_svc_unit = (
            sim.tax_unit("ar_claims_military_service_income_exemption", period)
            if pin_mil_svc
            else None
        )
        waived_mil_indiv = (
            where(
                tax_unit("ar_claims_military_service_income_exemption", period),
                0,
                mil_pay_raw,
            )
            if pin_mil_svc
            else np.zeros(person.count, dtype=np.float32)
        )

        # If ar_agi_indiv was supplied directly (without ar_agi_joint), infer
        # whether each spouse's supplied individual AGI already reflects a
        # claimed or waived retirement exemption, accounting for any waived
        # active-duty military pay included in ar_agi_indiv.
        agi_indiv_false = None
        agi_indiv_true = None
        if agi_indiv_supplied and not agi_joint_supplied:
            supplied_agi_indiv = person("ar_agi_indiv", period)
            agi_indiv_false = where(
                is_dependent,
                0,
                max_(gross_indiv + waived_mil_indiv - exempt_if_false, 0),
            )
            agi_indiv_true = where(
                is_dependent,
                0,
                max_(gross_indiv + waived_mil_indiv - exempt_if_true, 0),
            )
            indiv_differs = np.abs(agi_indiv_false - agi_indiv_true) > 1e-3
            err_indiv_false = np.abs(supplied_agi_indiv - agi_indiv_false)
            err_indiv_true = np.abs(supplied_agi_indiv - agi_indiv_true)
            inferred_indiv = where(
                err_indiv_true + 1e-3 < err_indiv_false,
                True,
                where(err_indiv_false + 1e-3 < err_indiv_true, False, default_claims),
            )
            default_claims = where(
                can_use_sep_person & can_infer & indiv_differs,
                inferred_indiv,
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
        required_special = np.zeros(person.count, dtype=int)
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
            indexed_no_special = tax_unit.sum(
                head_or_spouse.astype(int)
            ) + fs_extra.astype(int)
            additional_no_special = tax_unit.sum(
                head_or_spouse
                * (aged.astype(int) + blind.astype(int) + deaf.astype(int))
            )
            base_no_special = (
                indexed_no_special * p_pc.amount.base
                + additional_no_special * p_pc.amount.additional
            )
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

            total_aged = tax_unit.sum(head_or_spouse & aged).astype(int)
            required_special = np.minimum(np.maximum(implied_special, 0), total_aged)
            aged_always_special = tax_unit.sum(
                head_or_spouse & aged & ~is_opt_candidate
            ).astype(int)
            aged_candidates = tax_unit.sum(
                head_or_spouse & aged & is_opt_candidate
            ).astype(int)
            needed_from_candidates = np.maximum(
                required_special - aged_always_special, 0
            )
            force_all_aged = (aged_candidates > 0) & (
                needed_from_candidates >= aged_candidates
            )
            forced_waive_65_special = (
                head_or_spouse & aged & is_opt_candidate & force_all_aged
            )
            default_claims = default_claims & ~forced_waive_65_special

        pre_unit_supplied = has_input_for_period(sim, _PRE_CREDIT_UNIT_VAR, period)
        pre_joint_supplied = has_input_for_period(sim, _PRE_CREDIT_JOINT_VAR, period)
        pre_indiv_supplied = has_input_for_period(sim, _PRE_CREDIT_INDIV_VAR, period)
        taxable_joint_supplied = has_input_for_period(
            sim, "ar_taxable_income_joint", period
        )
        taxable_indiv_supplied = has_input_for_period(
            sim, "ar_taxable_income_indiv", period
        )
        net_ti_joint_supplied = has_input_for_period(
            sim, "ar_net_taxable_income_joint", period
        )
        joint_fixed = agi_joint_supplied
        joint_fixed_person = agi_joint_supplied & ~lumped_agi_ambiguous
        # When ar_agi_indiv is supplied and both alternatives floor to 0 (e.g.
        # Act 141 -10 loss vs 0), keep optimization open only for that tax unit
        # so an ambiguous couple in a batch cannot affect unrelated units.
        agi_indiv_ambiguous = np.zeros(person.count, dtype=bool)
        if agi_indiv_supplied and not agi_joint_supplied:
            ambig_mask = (
                can_use_sep_person
                & can_infer
                & (np.abs(agi_indiv_false - agi_indiv_true) <= 1e-3)
            )
            agi_indiv_ambiguous = tax_unit.any(ambig_mask)
        sep_fixed_person = agi_indiv_supplied & ~agi_indiv_ambiguous
        has_unfixed_joint = can_use_joint_person & ~joint_fixed_person
        has_unfixed_sep = can_use_sep_person & ~sep_fixed_person
        blocked_person = forced_waive_65_special | ~(
            has_unfixed_joint | has_unfixed_sep
        )
        in_ar = person.household("state_code", period) == StateCode.AR
        candidate = in_ar & head_or_spouse & is_opt_candidate & ~blocked_person

        if not np.any(candidate):
            return default_claims

        is_head = person("is_tax_unit_head", period)
        slot_a = candidate & is_head
        slot_b = candidate & ~is_head
        age_person = person("age", period)
        person_idx = np.arange(person.count, dtype=int)

        need_files_sep = (
            joint_fixed
            or agi_indiv_supplied
            or taxable_joint_supplied
            or taxable_indiv_supplied
            or net_ti_joint_supplied
            or pre_joint_supplied
            or pre_indiv_supplied
            or pre_unit_supplied
        )
        check_ti_joint = taxable_joint_supplied and not agi_joint_supplied
        check_ti_indiv = taxable_indiv_supplied and not agi_indiv_supplied
        check_net_ti_joint = net_ti_joint_supplied and not agi_joint_supplied
        check_agi_indiv = agi_indiv_supplied and not agi_joint_supplied
        supplied_ti_joint = (
            tax_unit.sum(person("ar_taxable_income_joint", period))
            if check_ti_joint
            else None
        )
        supplied_ti_indiv = (
            person("ar_taxable_income_indiv", period) if check_ti_indiv else None
        )
        supplied_net_ti_joint = (
            tax_unit.sum(person("ar_net_taxable_income_joint", period))
            if check_net_ti_joint
            else None
        )
        supplied_agi_indiv_chk = (
            person("ar_agi_indiv", period) if check_agi_indiv else None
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

        def _eval_unoverridden_pre_credit(branch, files_sep_val):
            p_main = parameters(period).gov.states.ar.tax.income.rates.main
            calc_pj = None
            calc_pi = None
            if pre_joint_supplied or pre_unit_supplied:
                pj_var = sim.tax_benefit_system.variables[_PRE_CREDIT_JOINT_VAR]
                calc_pj = pj_var.get_formula(period)(branch.person, period, parameters)
            if pre_indiv_supplied or pre_unit_supplied:
                from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
                    ar_regular_income_tax,
                )

                ti_i = branch.calculate("ar_taxable_income_indiv", period)
                calc_pi = max_(ar_regular_income_tax(ti_i, p_main), 0)
            calc_pu = None
            if pre_unit_supplied:
                fs = (
                    files_sep_val
                    if files_sep_val is not None
                    else tax_unit.project(
                        branch.calculate("ar_files_separately", period)
                    )
                )
                calc_pu = where(fs, tax_unit.sum(calc_pi), tax_unit.sum(calc_pj))
            return calc_pu, calc_pj, calc_pi

        def eval_branch(claims_mask, tag):
            reserved = set(sim._get_visible_branch_names()) | set(sim.branches)
            suffix = 0
            branch_name = f"__ar_ret_opt_{tag}"
            while branch_name in reserved:
                suffix += 1
                branch_name = f"__ar_ret_opt_{tag}_{suffix}"
            branch_overrides = {
                "ar_claims_retirement_or_disability_benefits_exemption_person": claims_mask
            }
            if p_retirement.military_retirement_fully_exempt:
                # Pin the already-selected military retirement election so the
                # civilian and military optimizers cannot choose mutually
                # incompatible winning flags from different branches.
                branch_overrides["ar_claims_military_retirement_exemption_person"] = (
                    claims_mil_ret
                )
            if pin_mil_svc:
                # Pin the already-selected active-duty military pay election so
                # active-duty and retirement optimizers agree on one combination.
                branch_overrides["ar_claims_military_service_income_exemption"] = (
                    claims_mil_svc_unit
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
                uses_low_income = (
                    tax_unit.project(
                        branch.calculate("ar_uses_low_income_tax_tables", period)
                    )
                    if (taxable_joint_supplied or check_net_ti_joint)
                    else None
                )
                files_sep = (
                    tax_unit.project(branch.calculate("ar_files_separately", period))
                    if need_files_sep
                    else None
                )
                if check_ti_joint:
                    b_agi_j = branch.calculate("ar_agi_joint", period)
                    b_ded_j = branch.calculate("ar_deduction_joint", period)
                    calc_ti_j = max_(tax_unit.sum(b_agi_j) - tax_unit.sum(b_ded_j), 0)
                    err_ti_j = np.abs(calc_ti_j - supplied_ti_joint)
                else:
                    err_ti_j = None
                if check_ti_indiv:
                    b_agi_i = branch.calculate("ar_agi_indiv", period)
                    b_ded_i = branch.calculate("ar_deduction_indiv", period)
                    calc_ti_i = max_(b_agi_i - b_ded_i, 0)
                    err_ti_i = tax_unit.sum(
                        where(
                            head_or_spouse, np.abs(calc_ti_i - supplied_ti_indiv), 0.0
                        )
                    )
                else:
                    err_ti_i = None
                if check_net_ti_joint:
                    b_agi_j2 = branch.calculate("ar_agi_joint", period)
                    b_ded_j2 = branch.calculate("ar_deduction_joint", period)
                    calc_net_j = where(
                        uses_low_income,
                        max_(tax_unit.sum(b_agi_j2), 0),
                        max_(tax_unit.sum(b_agi_j2) - tax_unit.sum(b_ded_j2), 0),
                    )
                    err_net_j = np.abs(calc_net_j - supplied_net_ti_joint)
                else:
                    err_net_j = None
                if check_agi_indiv:
                    b_claims_mil_i = tax_unit.project(
                        branch.calculate(
                            "ar_claims_military_service_income_exemption", period
                        )
                    )
                    waived_mil_i = where(
                        b_claims_mil_i,
                        0,
                        max_(person("military_service_income", period), 0),
                    )
                    calc_agi_i = where(
                        is_dependent,
                        0,
                        max_(
                            gross_indiv
                            + waived_mil_i
                            - where(claims_mask, exempt_if_true, exempt_if_false),
                            0,
                        ),
                    )
                    err_agi_i = tax_unit.sum(
                        where(
                            head_or_spouse,
                            np.abs(calc_agi_i - supplied_agi_indiv_chk),
                            0.0,
                        )
                    )
                else:
                    err_agi_i = None
                err_pre_unit = None
                err_pre_joint = None
                err_pre_indiv = None
                if pre_unit_supplied or pre_joint_supplied or pre_indiv_supplied:
                    calc_pu, calc_pj, calc_pi = _eval_unoverridden_pre_credit(
                        branch, files_sep
                    )
                    if pre_unit_supplied:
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
                    uses_low_income,
                    files_sep,
                    err_ti_j,
                    err_ti_i,
                    err_net_j,
                    err_agi_i,
                    err_pre_unit,
                    err_pre_joint,
                    err_pre_indiv,
                )
            finally:
                sim.branches.pop(branch_name, None)

        keep_claims = default_claims.copy()
        flip_a_claims = default_claims ^ slot_a
        flip_b_claims = default_claims ^ slot_b
        flip_both_claims = default_claims ^ (slot_a | slot_b)

        keep_res = eval_branch(keep_claims, "keep_both")
        if np.any(slot_a):
            flip_a_res = eval_branch(flip_a_claims, "flip_head")
        else:
            flip_a_res = None
        if np.any(slot_b):
            flip_b_res = eval_branch(flip_b_claims, "flip_spouse")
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

        def _min_err_at(idx):
            if all_results[0][idx] is None:
                return None
            m = all_results[0][idx].copy()
            for r in all_results[1:]:
                m = np.minimum(m, r[idx])
            return m

        min_err_ti_j = _min_err_at(3)
        min_err_ti_i = _min_err_at(4)
        min_err_net_j = _min_err_at(5)
        min_err_agi_i = _min_err_at(6)
        min_err_pre_unit = _min_err_at(7)
        min_err_pre_joint = _min_err_at(8)
        min_err_pre_indiv = _min_err_at(9)

        default_violates_special = (
            tax_unit.sum(head_or_spouse & aged & ~default_claims).astype(int)
            < required_special
        )
        tu_has_unfixed_joint = tax_unit.any(has_unfixed_joint)
        tu_has_unfixed_sep = tax_unit.any(has_unfixed_sep)

        def score_choice(claims_mask, res, is_default=False):
            if res is None:
                return np.full(person.count, np.inf)
            (
                tax,
                uses_li,
                files_sep,
                err_ti_j,
                err_ti_i,
                err_net_j,
                err_agi_i,
                err_pre_unit,
                err_pre_joint,
                err_pre_indiv,
            ) = res
            eligible_special = tax_unit.sum(
                head_or_spouse & aged & ~claims_mask
            ).astype(int)
            valid = eligible_special >= required_special

            if joint_fixed and not is_default and files_sep is not None:
                matches_lumped = (
                    lumped_agi_ambiguous
                    & (lumped_unit_err_fn(claims_mask) <= min_lumped_err + 1e-2)
                    if lumped_unit_err_fn is not None
                    else np.zeros(person.count, dtype=bool)
                )
                valid = valid & (
                    (files_sep & tu_has_unfixed_sep)
                    | (~files_sep & matches_lumped)
                    | default_violates_special
                )

            if check_agi_indiv and files_sep is not None:
                matches_agi_i = where(
                    min_err_agi_i <= 1.0,
                    err_agi_i <= min_err_agi_i + 1e-2,
                    is_default,
                )
                valid = valid & (~files_sep | matches_agi_i | default_violates_special)

            if check_ti_joint and uses_li is not None and files_sep is not None:
                on_fixed_reg_joint = ~files_sep & ~uses_li
                matches_supplied_ti_j = where(
                    min_err_ti_j <= 1.0,
                    err_ti_j <= min_err_ti_j + 1e-2,
                    is_default,
                )
                valid = valid & (
                    ~on_fixed_reg_joint
                    | matches_supplied_ti_j
                    | default_violates_special
                )

            if check_net_ti_joint and files_sep is not None:
                matches_net_j = where(
                    min_err_net_j <= 1.0,
                    err_net_j <= min_err_net_j + 1e-2,
                    is_default,
                )
                valid = valid & (files_sep | matches_net_j | default_violates_special)

            if check_ti_indiv and files_sep is not None:
                matches_supplied_ti_i = where(
                    min_err_ti_i <= 1.0,
                    err_ti_i <= min_err_ti_i + 1e-2,
                    is_default,
                )
                valid = valid & (
                    ~files_sep | matches_supplied_ti_i | default_violates_special
                )

            if pre_unit_supplied:
                matches_pu = where(
                    min_err_pre_unit <= 1.0,
                    err_pre_unit <= min_err_pre_unit + 1e-2,
                    is_default,
                )
                valid = valid & (matches_pu | default_violates_special)

            if pre_joint_supplied and files_sep is not None:
                matches_pj = where(
                    min_err_pre_joint <= 1.0,
                    err_pre_joint <= min_err_pre_joint + 1e-2,
                    is_default,
                )
                valid = valid & (files_sep | matches_pj | default_violates_special)

            if pre_indiv_supplied and files_sep is not None:
                matches_pi = where(
                    min_err_pre_indiv <= 1.0,
                    err_pre_indiv <= min_err_pre_indiv + 1e-2,
                    is_default,
                )
                valid = valid & (~files_sep | matches_pi | default_violates_special)

            return where(valid, tax, np.inf)

        tol = 1e-3
        keep_tax = score_choice(keep_claims, keep_res, is_default=True)
        flip_a_tax = score_choice(flip_a_claims, flip_a_res)
        flip_b_tax = score_choice(flip_b_claims, flip_b_res)
        flip_both_tax = score_choice(flip_both_claims, flip_both_res)

        # Symmetric, head/spouse-label-independent tie-breaker between flipping
        # slot_a vs slot_b when both produce equal tax: prefer flipping the
        # spouse with smaller effective exemption delta, then smaller
        # ar_gross_income_indiv, then older age, then smaller person array index.
        ex_delta = where(
            has_smaller_civilian_option,
            eff_mil_ret - civilian_exempt_act141,
            potential_exemption,
        )
        ex_a = tax_unit.sum(where(slot_a, ex_delta, 0.0))
        ex_b = tax_unit.sum(where(slot_b, ex_delta, 0.0))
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
        both_finite = np.isfinite(flip_a_tax) & np.isfinite(flip_b_tax)
        safe_a = where(both_finite, flip_a_tax, 0.0)
        safe_b = where(both_finite, flip_b_tax, 0.0)
        tax_diff = where(both_finite, np.abs(safe_a - safe_b), np.inf)
        pick_a_over_b = where(
            both_finite & (tax_diff <= tol),
            a_preferred_on_tie,
            flip_a_tax < flip_b_tax,
        )
        best_single_tax = where(pick_a_over_b, flip_a_tax, flip_b_tax)
        best_single_claims = where(pick_a_over_b, flip_a_claims, flip_b_claims)

        # Evaluate keeping default_claims first so ties preserve the default
        # (unless keep_claims is disallowed -> np.inf).
        best_tax = keep_tax
        best_claims = keep_claims

        single_better = best_single_tax < best_tax - tol
        best_tax = where(single_better, best_single_tax, best_tax)
        best_claims = where(single_better, best_single_claims, best_claims)

        both_better = flip_both_tax < best_tax - tol
        best_claims = where(both_better, flip_both_claims, best_claims)

        return best_claims
