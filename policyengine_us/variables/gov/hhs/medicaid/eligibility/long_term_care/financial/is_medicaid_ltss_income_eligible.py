from policyengine_us.model_api import *


def _hi_recover_cents64(arr):
    arr32 = np.asarray(arr, dtype=np.float32)
    a64 = arr32.astype(np.float64)
    r2 = np.round(a64, 2)
    unique_cent = (
        (r2.astype(np.float32) == arr32)
        & (np.round(r2 - 0.01, 2).astype(np.float32) != arr32)
        & (np.round(r2 + 0.01, 2).astype(np.float32) != arr32)
    )
    return np.where(unique_cent, r2, a64)


def _resolve_couple_ind_and_joint_resources64(person, period, branch_name="default"):
    """Return `(own_res64, joint_res64)` for VT/HI 2-person couple selectors and
    resource screens, honoring explicit `$0` individual resources alongside a
    nonzero aggregate AND honoring exact-cent aggregate and precision-residual
    inputs identically to `medicaid_ltss_csra_resource_eligible`."""
    sim = getattr(person, "simulation", None)
    raw_cr_f = np.asarray(
        max_(person("medicaid_ltss_countable_resources", period), 0), dtype=np.float64
    )
    raw_cr_r = np.asarray(
        person("medicaid_ltss_countable_resources_precision_residual", period),
        dtype=np.float64,
    )
    cr_cents = np.asarray(
        person("medicaid_ltss_countable_resources_cents", period), dtype=np.int64
    )
    has_cr_cents = cr_cents >= 0
    cr64 = np.where(
        has_cr_cents,
        cr_cents.astype(np.float64) / 100.0,
        np.maximum(
            np.where(
                raw_cr_r != 0.0, raw_cr_f + raw_cr_r, _hi_recover_cents64(raw_cr_f)
            ),
            0.0,
        ),
    )
    raw_ind_f = np.asarray(
        max_(person("medicaid_ltss_individual_countable_resources", period), 0),
        dtype=np.float64,
    )
    raw_ind_r = np.asarray(
        person(
            "medicaid_ltss_individual_countable_resources_precision_residual", period
        ),
        dtype=np.float64,
    )
    ind_res64 = np.maximum(
        np.where(
            raw_ind_r != 0.0, raw_ind_f + raw_ind_r, _hi_recover_cents64(raw_ind_f)
        ),
        0.0,
    )
    ind_res_h = (
        person.get_holder("medicaid_ltss_individual_countable_resources")
        if sim is not None
        else None
    )
    has_ind_res = ind_res_h is not None and (
        len(ind_res_h.get_input_periods(branch_name=branch_name)) > 0
    )
    cr_mk_h = (
        person.get_holder("medicaid_ltss_countable_resources_explicit_marker")
        if sim is not None
        and "medicaid_ltss_countable_resources_explicit_marker"
        in sim.tax_benefit_system.variables
        else None
    )
    cr_row_exp = (
        np.asarray(
            person("medicaid_ltss_countable_resources_explicit_marker", period),
            dtype=bool,
        )
        if cr_mk_h is not None
        and period in cr_mk_h.get_input_periods(branch_name=branch_name)
        else np.zeros(person.count, dtype=bool)
    )
    # Also check situation_input (and legacy input_situation / builder input)
    # for explicit per-person individual resources (including explicit $0
    # alongside an aggregate countable_resources input — Batch 15 R8 P1 #6).
    ind_exp_sit = np.zeros(person.count, dtype=bool)
    if has_ind_res and sim is not None:
        sit_r = (
            getattr(sim, "situation_input", None)
            or getattr(sim, "input_situation", None)
            or getattr(sim, "_ltss_builder_input", None)
        )
        ppl_r = sit_r.get("people") if isinstance(sit_r, dict) else None
        if isinstance(ppl_r, dict) and len(ppl_r) > 0:
            from policyengine_core import periods as _pe_vt_hi

            def _has_ind_res_by_period(pd_obj):
                if not isinstance(pd_obj, dict):
                    return False
                if "medicaid_ltss_individual_countable_resources" not in pd_obj:
                    return False
                _v_ir = pd_obj["medicaid_ltss_individual_countable_resources"]
                if not isinstance(_v_ir, dict):
                    return True
                for _pk_s in _v_ir:
                    try:
                        if _pe_vt_hi.period(str(_pk_s)).start <= period.stop:
                            return True
                    except Exception:
                        return True
                return False

            pids_r = list(ppl_r.keys())
            if len(pids_r) == person.count:
                for i_p, pid_p in enumerate(pids_r):
                    if _has_ind_res_by_period(ppl_r.get(pid_p)):
                        ind_exp_sit[i_p] = True
            elif person.count % len(pids_r) == 0:
                base_e = np.array(
                    [_has_ind_res_by_period(ppl_r.get(pid_p)) for pid_p in pids_r],
                    dtype=bool,
                )
                ind_exp_sit = np.tile(base_e, person.count // len(pids_r))
            # Batch 15 R10 P1 #7: Also recognize axes that sweep
            # medicaid_ltss_individual_countable_resources directly (e.g.
            # min=0, max=1, count=2, index=0) using Core's exact slice
            # mask[ax_idx::len(pids_r)] = True so $0 axis cells stay explicit.
            axes_r = sit_r.get("axes") if isinstance(sit_r, dict) else None
            if isinstance(axes_r, (list, tuple)):
                import operator as _op_vt_hi

                _n_base_r = len(pids_r)
                for _dim_r in axes_r:
                    if not isinstance(_dim_r, (list, tuple)):
                        continue
                    for _ax_r in _dim_r:
                        if not isinstance(_ax_r, dict):
                            continue
                        if (
                            str(_ax_r.get("name", ""))
                            != "medicaid_ltss_individual_countable_resources"
                        ):
                            continue
                        _ax_p_r = _ax_r.get("period")
                        if _ax_p_r is not None:
                            try:
                                _ax_p_obj = _pe_vt_hi.period(str(_ax_p_r))
                                # Batch 15 R11 P1 #5: Core carries earlier-period
                                # axis sweeps forward (e.g. July -> August), so
                                # only skip axes starting strictly after `period`.
                                if _ax_p_obj.start > period.start:
                                    continue
                            except Exception:
                                pass
                        try:
                            _ax_idx_r = _op_vt_hi.index(_ax_r.get("index", 0))
                        except TypeError:
                            _ax_idx_r = 0
                        ind_exp_sit[_ax_idx_r::_n_base_r] = True
    # If either spouse in the marital unit supplied individual resources, honor
    # individual resources for the reporting spouse (preserving explicit $0 own
    # assets); if the other spouse omitted individual resources while an
    # aggregate/joint couple total is present, attribute the unexplained
    # remainder (joint_res64 - partner_ind_sum) to the omitted spouse so an
    # explicit $0 for one spouse never zeroes out the other spouse's share of
    # the joint pool.
    mu_has_agg_cents = np.asarray(person.marital_unit.any(has_cr_cents), dtype=bool)
    mu_has_agg_exp = np.asarray(person.marital_unit.any(cr_row_exp), dtype=bool)
    row_has_ind = has_ind_res & (ind_exp_sit | (ind_res64 > 0.0))
    mu_has_ind = has_ind_res & np.asarray(
        person.marital_unit.any(row_has_ind),
        dtype=bool,
    )
    joint_from_ind = np.asarray(person.marital_unit.sum(ind_res64), dtype=np.float64)
    joint_agg_cents = np.asarray(
        person.marital_unit.max(np.where(has_cr_cents, cr64, 0.0)), dtype=np.float64
    )
    joint_agg_exp = np.asarray(
        person.marital_unit.max(np.where(cr_row_exp, cr64, 0.0)), dtype=np.float64
    )
    joint_agg_any = np.asarray(person.marital_unit.max(cr64), dtype=np.float64)
    joint_res64 = np.where(
        mu_has_agg_cents,
        joint_agg_cents,
        np.where(
            mu_has_agg_exp,
            joint_agg_exp,
            np.where(mu_has_ind, joint_from_ind, joint_agg_any),
        ),
    )
    partner_ind_sum = np.asarray(
        person.marital_unit.sum(np.where(row_has_ind, ind_res64, 0.0)),
        dtype=np.float64,
    )
    unexplained_res64 = np.maximum(joint_res64 - partner_ind_sum, 0.0)
    own_res64 = np.where(
        row_has_ind,
        ind_res64,
        np.where(
            mu_has_ind & (mu_has_agg_cents | mu_has_agg_exp),
            unexplained_res64,
            np.where(mu_has_ind, ind_res64, joint_res64),
        ),
    )
    return own_res64, joint_res64


def compute_hi_ltss_net_and_ocn64(
    person,
    period,
    parameters,
    gross_unearned64=None,
    gross_earned64=None,
    irwe64=None,
    bwe64=None,
):
    """Compute Hawaii MAGI-excepted monthly net income, OCN eligibility, and
    same-room couple joint-vs-separate selection.

    Implements Haw. Code R. §§ 17-1719-10, 17-1719-11.1(a)(3), 17-1724.1-53,
    17-1724.1-56(1)-(8), federal 42 U.S.C. §§ 1382a(b)(4)(A), 1396a(r)(2)(A)
    and 20 C.F.R. § 416.1112(c)(8) post-halving BWE capped per blind spouse's
    own earned income, approved SPA HI-19-0001 p. 12 more-advantageous joint
    vs. separate treatment for same-room couples, and the intra-month
    January 13, 2026 Med-QUEST OCN transition ($1,500->$1,530 ind;
    $2,027->$2,075 couple).
    """
    import calendar
    from policyengine_core import periods as pe_periods

    from policyengine_us.tools.ltss_mn_inputs import (
        compute_ltss_month_age,
        eval_reformed_sparse_var_core,
        is_var_abolished,
    )
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_financial_pathway import (
        ssdi_active_in_period,
    )

    hi_au_size = np.asarray(
        person("medicaid_ltss_non_delaware_assistance_unit_size", period), dtype=int
    )
    direct_ci_mask = np.zeros(person.count, dtype=bool)
    direct_ci64 = np.zeros(person.count, dtype=np.float64)
    if gross_unearned64 is None:
        gu_raw = np.asarray(
            person("medicaid_ltss_gross_unearned_income", period), dtype=np.float64
        )
        gu_res = np.asarray(
            person("medicaid_ltss_gross_unearned_income_precision_residual", period),
            dtype=np.float64,
        )
        rep_u_res = np.asarray(
            person(
                "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                period,
            ),
            dtype=np.float64,
        )
        eff_u_res = np.where(gu_res != 0.0, gu_res, rep_u_res)
        gross_unearned64 = np.maximum(
            np.where(eff_u_res != 0.0, gu_raw + eff_u_res, _hi_recover_cents64(gu_raw)),
            0.0,
        )
    if gross_earned64 is None:
        ge_raw = np.asarray(
            person("medicaid_ltss_gross_earned_income", period), dtype=np.float64
        )
        ge_res = np.asarray(
            person("medicaid_ltss_gross_earned_income_precision_residual", period),
            dtype=np.float64,
        )
        rep_e_res = np.asarray(
            person(
                "medicaid_ltss_reported_gross_earned_income_precision_residual",
                period,
            ),
            dtype=np.float64,
        )
        eff_e_res = np.where(ge_res != 0.0, ge_res, rep_e_res)
        gross_earned64 = np.maximum(
            np.where(eff_e_res != 0.0, ge_raw + eff_e_res, _hi_recover_cents64(ge_raw)),
            0.0,
        )
    # Honor direct countable_income / individual_countable_income overrides,
    # holder inputs, and Core formula reforms so pathway routing and income
    # testing agree on $4,000 direct/reformed countable income -> MN pathway.
    hi_sim = getattr(person, "simulation", None)
    hi_bn = getattr(hi_sim, "branch_name", "default")
    ci_abol_hi = is_var_abolished(parameters, period, "medicaid_ltss_countable_income")
    ind_abol_hi = is_var_abolished(
        parameters, period, "medicaid_ltss_individual_countable_income"
    )
    direct_sep_ci64 = np.zeros(person.count, dtype=np.float64)
    direct_sep_mask = np.zeros(person.count, dtype=bool)
    direct_cpl_ci64 = np.zeros(person.count, dtype=np.float64)
    direct_cpl_mask = np.zeros(person.count, dtype=bool)
    ov_ind = np.asarray(
        person("medicaid_ltss_individual_countable_income_override", period),
        dtype=np.float64,
    )
    ov_ind_res = np.asarray(
        person(
            "medicaid_ltss_individual_countable_income_precision_residual",
            period,
        ),
        dtype=np.float64,
    )
    has_ov_ind = (ov_ind >= 0.0) & (not ind_abol_hi) & (not ci_abol_hi)
    if np.any(has_ov_ind):
        ind_ov_v = np.maximum(
            np.where(
                ov_ind_res != 0.0,
                ov_ind + ov_ind_res,
                _hi_recover_cents64(ov_ind),
            ),
            0.0,
        )
        direct_sep_ci64 = np.where(has_ov_ind, ind_ov_v, direct_sep_ci64)
        direct_sep_mask = direct_sep_mask | has_ov_ind
    if hi_sim is not None and not ci_abol_hi:
        if not ind_abol_hi:
            ref_ind_ci = eval_reformed_sparse_var_core(
                person,
                period,
                parameters,
                "medicaid_ltss_individual_countable_income",
                branch_name=hi_bn,
            )
            if ref_ind_ci is not None:
                direct_sep_ci64 = np.maximum(
                    np.asarray(ref_ind_ci, dtype=np.float64), 0.0
                )
                direct_sep_mask = np.ones(person.count, dtype=bool)
            ind_h = person.get_holder("medicaid_ltss_individual_countable_income")
            if ind_h is not None and period in ind_h.get_input_periods(
                branch_name=hi_bn
            ):
                ind_mk = np.asarray(
                    person(
                        "medicaid_ltss_individual_countable_income_explicit_marker",
                        period,
                    ),
                    dtype=bool,
                )
                use_ind_d = (
                    ind_mk if np.any(ind_mk) else np.ones(person.count, dtype=bool)
                )
                ind_v = np.asarray(
                    person("medicaid_ltss_individual_countable_income", period),
                    dtype=np.float64,
                )
                ind_r = np.asarray(
                    person(
                        "medicaid_ltss_individual_countable_income_precision_residual",
                        period,
                    ),
                    dtype=np.float64,
                )
                ind_d64 = np.maximum(
                    np.where(ind_r != 0.0, ind_v + ind_r, _hi_recover_cents64(ind_v)),
                    0.0,
                )
                direct_sep_ci64 = np.where(use_ind_d, ind_d64, direct_sep_ci64)
                direct_sep_mask = direct_sep_mask | use_ind_d
        ref_ci = eval_reformed_sparse_var_core(
            person,
            period,
            parameters,
            "medicaid_ltss_countable_income",
            branch_name=hi_bn,
        )
        if ref_ci is not None:
            direct_cpl_ci64 = np.maximum(np.asarray(ref_ci, dtype=np.float64), 0.0)
            direct_cpl_mask = np.ones(person.count, dtype=bool)
        ci_h = person.get_holder("medicaid_ltss_countable_income")
        if ci_h is not None and period in ci_h.get_input_periods(branch_name=hi_bn):
            ci_mk = np.asarray(
                person("medicaid_ltss_countable_income_explicit_marker", period),
                dtype=bool,
            )
            use_ci_d = ci_mk if np.any(ci_mk) else np.ones(person.count, dtype=bool)
            ci_v = np.asarray(
                person("medicaid_ltss_countable_income", period), dtype=np.float64
            )
            ci_r = np.asarray(
                person("medicaid_ltss_countable_income_precision_residual", period),
                dtype=np.float64,
            )
            ci_d64 = np.maximum(
                np.where(ci_r != 0.0, ci_v + ci_r, _hi_recover_cents64(ci_v)),
                0.0,
            )
            direct_cpl_ci64 = np.where(use_ci_d, ci_d64, direct_cpl_ci64)
            direct_cpl_mask = direct_cpl_mask | use_ci_d
    ov_ci = np.asarray(
        person("medicaid_ltss_countable_income_override", period), dtype=np.float64
    )
    ov_ci_res = np.asarray(
        person("medicaid_ltss_countable_income_override_precision_residual", period),
        dtype=np.float64,
    )
    has_ov_ci = (ov_ci >= 0.0) & (not ci_abol_hi)
    if np.any(has_ov_ci):
        ov_val = np.maximum(
            np.where(ov_ci_res != 0.0, ov_ci + ov_ci_res, _hi_recover_cents64(ov_ci)),
            0.0,
        )
        direct_cpl_ci64 = np.where(has_ov_ci, ov_val, direct_cpl_ci64)
        direct_cpl_mask = direct_cpl_mask | has_ov_ci
    if ci_abol_hi:
        direct_sep_ci64 = np.zeros(person.count, dtype=np.float64)
        direct_sep_mask = np.ones(person.count, dtype=bool)
        direct_cpl_ci64 = np.zeros(person.count, dtype=np.float64)
        direct_cpl_mask = np.ones(person.count, dtype=bool)

    # HAR §§ 17-1719-10(a) and 17-1719-11.1 use calendar-month attainment in
    # the eligibility month (turning 65 on July 15 qualifies in July).
    age_hi, _ = compute_ltss_month_age(
        person, period, branch_name=hi_bn, calendar_month_attainment=True
    )
    is_blind_hi = np.asarray(person("is_blind", period.this_year), dtype=bool)
    ssdi_hi = ssdi_active_in_period(person, period)
    sga_hi = np.asarray(person("ssi_engaged_in_sga", period.this_year), dtype=bool)
    ssi_dis_hi = np.asarray(person("is_ssi_disabled", period.this_year), dtype=bool)
    ssi_dis_exp_hi = np.asarray(
        person("medicaid_ltss_is_ssi_disabled_explicit_marker", period.this_year),
        dtype=bool,
    )
    meets_dis_hi = np.asarray(
        person("meets_ssi_disability_criteria", period.this_year), dtype=bool
    )
    # HAR § 17-1719-10.2: SGA bars disability qualification unless explicit
    # is_ssi_disabled=True or active Title II SSDI applies; never accept
    # meets_ssi_disability_criteria or general is_disabled when explicit
    # is_ssi_disabled=False or SGA=True.
    is_dis_hi = (
        ssi_dis_hi
        | (
            (
                meets_dis_hi
                | np.asarray(person("is_disabled", period.this_year), dtype=bool)
            )
            & (~sga_hi)
            & (~(ssi_dis_exp_hi & (~ssi_dis_hi)))
        )
        | ssdi_hi
    )
    if irwe64 is None:
        irwe_elig = (
            is_dis_hi
            & (~is_blind_hi)
            & (
                (age_hi < 65)
                | np.asarray(
                    person(
                        "medicaid_ltss_received_disability_payments_before_age_65",
                        period,
                    ),
                    dtype=bool,
                )
            )
        )
        irwe64 = np.where(
            irwe_elig,
            _hi_recover_cents64(
                max_(
                    person("medicaid_ltss_impairment_related_work_expenses", period), 0
                )
            ),
            0.0,
        )
    else:
        irwe64 = np.maximum(_hi_recover_cents64(irwe64), 0.0)
    if bwe64 is None:
        bwe_elig = is_blind_hi & (
            (age_hi < 65)
            | np.asarray(
                person("medicaid_ltss_received_blind_payments_before_age_65", period),
                dtype=bool,
            )
        )
        bwe64 = np.where(
            bwe_elig,
            _hi_recover_cents64(
                max_(person("medicaid_ltss_blind_work_expenses", period), 0)
            ),
            0.0,
        )
    else:
        bwe64 = np.maximum(_hi_recover_cents64(bwe64), 0.0)

    # Pub. L. 103-286 § 1(a), HAR § 17-1724.1-39(a)(1)(B), HI Approved State
    # Plan SPA HI-19-0001 p. 18 / Attachment 2.6-A Supplement 4 p. 122
    # (conflict us-hi:medicaid-ltss-va-aid-and-attendance-countable), &
    # 20 C.F.R. § 416.1124(c)(2), (12): exclude federally excluded non-income
    # receipts (e.g. Nazi persecution payments), VA Housebound allowances
    # (hi_medicaid_ltss_va_housebound_allowance_income), and single-month
    # wholly state/local needs-based assistance before the SSI general
    # exclusion; restrict the SSI general exclusion strictly to non-needs-based
    # unearned income (with unused portion spilling to earned income); count
    # ordinary VA Aid & Attendance in Hawaii's 209(b) determination; and read
    # SSI exclusion parameters dynamically from parameters(period).
    from policyengine_us.tools.ltss_mn_inputs import receives_ssi_for_period

    def _hi_single_month_with_res64(v_name, r_name, mk_name):
        if hi_sim is not None:
            ref_v64 = eval_reformed_sparse_var_core(
                person, period, parameters, v_name, branch_name=hi_bn
            )
            if ref_v64 is not None:
                return np.maximum(np.asarray(ref_v64, dtype=np.float64), 0.0)
        raw_v = np.asarray(person(v_name, period), dtype=np.float64)
        raw_r = np.asarray(person(r_name, period), dtype=np.float64)
        val64 = np.maximum(
            np.where(raw_r != 0.0, raw_v + raw_r, _hi_recover_cents64(raw_v)), 0.0
        )
        if hi_sim is None:
            return val64
        v_obj = hi_sim.tax_benefit_system.variables.get(v_name)
        if v_obj is not None and (
            v_obj.get_formula(period) is not None
            or bool(getattr(v_obj, "adds", None))
            or bool(getattr(v_obj, "subtracts", None))
        ):
            return val64
        vh = person.get_holder(v_name)
        in_ps = vh.get_input_periods(branch_name=hi_bn) if vh is not None else ()
        if period not in in_ps and period.this_year not in in_ps:
            return np.zeros(person.count, dtype=np.float64)
        if mk_name in hi_sim.tax_benefit_system.variables:
            mk_h = person.get_holder(mk_name)
            if mk_h is not None and period in mk_h.get_input_periods(branch_name=hi_bn):
                mk_a = np.asarray(person(mk_name, period), dtype=bool)
                if np.any(mk_a):
                    return np.where(mk_a, val64, 0.0)
        return val64

    hi_fed_non_inc = _hi_recover_cents64(
        max_(person("medicaid_ltss_excluded_non_income", period), 0)
    )
    hi_va_housebound = _hi_recover_cents64(
        max_(person("hi_medicaid_ltss_va_housebound_allowance_income", period), 0)
    )
    hi_sl_nb_raw = _hi_single_month_with_res64(
        "medicaid_ltss_state_local_needs_based_assistance",
        "medicaid_ltss_state_local_needs_based_assistance_precision_residual",
        "medicaid_ltss_state_local_needs_based_assistance_explicit_marker",
    )
    # Batch 15 R10 P1 #9 & R12 P1 #7 (42 C.F.R. § 435.121(f); SPA HI-19-0001 p. 20):
    # Exclude identified SSI cash benefits (medicaid_ltss_ssi_income) and
    # qualifying Hawaii Optional State Supplementation (hi_oss, when reported in
    # gross unearned income) alongside federal non-income exclusions and VA
    # Housebound allowances before applying Hawaii's $20 general exclusion.
    hi_ssi_inc = _hi_recover_cents64(
        max_(person("medicaid_ltss_ssi_income", period), 0)
    )
    hi_oss_amt = (
        _hi_recover_cents64(max_(person("hi_oss", period), 0))
        if hi_sim is not None and "hi_oss" in hi_sim.tax_benefit_system.variables
        else np.zeros(person.count, dtype=np.float64)
    )
    hi_has_rep_u = (
        np.asarray(
            person("medicaid_ltss_reported_gross_unearned_income", period),
            dtype=np.float64,
        )
        != -1.0
    ) | (
        np.asarray(
            person("medicaid_ltss_gross_unearned_income_override", period),
            dtype=np.float64,
        )
        >= 0.0
    )
    hi_oss_excl = np.where(hi_has_rep_u, hi_oss_amt, 0.0)
    hi_u_base64 = np.maximum(
        gross_unearned64 - hi_fed_non_inc - hi_va_housebound - hi_ssi_inc - hi_oss_excl,
        0.0,
    )
    hi_sl_nb = np.minimum(hi_sl_nb_raw, hi_u_base64)
    gross_unearned_eff64 = np.maximum(hi_u_base64 - hi_sl_nb, 0.0)
    hi_nb_raw = _hi_recover_cents64(
        max_(person("medicaid_ltss_qit_adjusted_needs_based_income", period), 0)
    )
    hi_nb_bar = np.maximum(hi_nb_raw - hi_sl_nb, 0.0)

    hi_ssi_ex = parameters(period).gov.ssa.ssi.income.exclusions
    hi_gen_ex = float(hi_ssi_ex.general)
    hi_earn_ex = float(hi_ssi_ex.earned)
    hi_keep_share = 1.0 - float(hi_ssi_ex.earned_share)

    # Cap IRWE and BWE per individual against that person's own monthly earned
    # income per 20 C.F.R. § 416.1112(c)(6),(8) and HAR § 17-1724.1-56(6).
    # Per 42 U.S.C. § 1396a(r)(2)(A) (no more restrictive than SSI) and
    # 42 U.S.C. § 1382a(b)(4)(A) / 20 C.F.R. § 416.1112(c)(8), BWE is deducted
    # AFTER the 1/2 earned-income disregard (capped at the blind individual's
    # own post-halving earned income), overriding HAR § 17-1724.1-56(6)-(7)'s
    # more-restrictive pre-halving sequence.
    own_irwe_cap = np.minimum(irwe64, gross_earned64)
    own_post_half_cap = hi_keep_share * np.maximum(gross_earned64 - own_irwe_cap, 0.0)
    own_bwe_cap = np.minimum(bwe64, own_post_half_cap)

    # Separate (individual) HI net income:
    is_cpl = hi_au_size == 2
    gen_u_sep = np.minimum(np.maximum(gross_unearned_eff64 - hi_nb_bar, 0.0), hi_gen_ex)
    u_rem_sep = np.maximum(gross_unearned_eff64 - gen_u_sep, 0.0)
    unused_20_sep = np.maximum(hi_gen_ex - gen_u_sep, 0.0)
    e_after_half_sep = hi_keep_share * np.maximum(
        gross_earned64 - unused_20_sep - hi_earn_ex - own_irwe_cap, 0.0
    )
    e_rem_sep = np.maximum(e_after_half_sep - np.minimum(bwe64, e_after_half_sep), 0.0)
    hi_net_sep_calc = np.floor(np.round(u_rem_sep + e_rem_sep, 6))
    hi_net_sep64 = np.where(
        direct_sep_mask,
        np.floor(np.round(direct_sep_ci64, 6)),
        np.where(
            (~is_cpl) & direct_cpl_mask,
            np.floor(np.round(direct_cpl_ci64, 6)),
            hi_net_sep_calc,
        ),
    )

    # Joint (couple) HI net income: treat whole-couple medicaid_ltss_countable_income
    # as a shared couple total (never double-summed across spouses), while summing
    # separate per-spouse medicaid_ltss_individual_countable_income values.
    cpl_u = np.asarray(person.marital_unit.sum(gross_unearned_eff64), dtype=np.float64)
    cpl_nb_bar = np.asarray(person.marital_unit.sum(hi_nb_bar), dtype=np.float64)
    cpl_e = np.asarray(person.marital_unit.sum(gross_earned64), dtype=np.float64)
    cpl_irwe = np.asarray(person.marital_unit.sum(own_irwe_cap), dtype=np.float64)
    cpl_bwe = np.asarray(person.marital_unit.sum(own_bwe_cap), dtype=np.float64)
    gen_u_cpl = np.minimum(np.maximum(cpl_u - cpl_nb_bar, 0.0), hi_gen_ex)
    u_rem_cpl = np.maximum(cpl_u - gen_u_cpl, 0.0)
    unused_20_cpl = np.maximum(hi_gen_ex - gen_u_cpl, 0.0)
    e_after_half_cpl = hi_keep_share * np.maximum(
        cpl_e - unused_20_cpl - hi_earn_ex - cpl_irwe, 0.0
    )
    e_rem_cpl = np.maximum(e_after_half_cpl - cpl_bwe, 0.0)
    hi_net_cpl_calc = np.floor(np.round(u_rem_cpl + e_rem_cpl, 6))
    cpl_any_shared = np.asarray(person.marital_unit.any(direct_cpl_mask), dtype=bool)
    cpl_shared_val = np.asarray(
        person.marital_unit.max(np.where(direct_cpl_mask, direct_cpl_ci64, 0.0)),
        dtype=np.float64,
    )
    cpl_any_sep_dir = np.asarray(person.marital_unit.any(direct_sep_mask), dtype=bool)
    # Batch 15 R7 P1 #5 & R8 P1 #7: When a same-room couple supplies a whole-
    # couple countable income total and one or both spouses omit separate own
    # income inputs, never evaluate a missing spouse's separate budget at
    # inferred $0 — attribute the unexplained remainder of the shared couple
    # total (or the full shared total when neither spouse reports own income).
    hi_row_has_own_inc = (
        direct_sep_mask
        | (
            np.asarray(
                person("medicaid_ltss_reported_gross_unearned_income", period),
                dtype=np.float64,
            )
            != -1.0
        )
        | (
            np.asarray(
                person("medicaid_ltss_reported_gross_earned_income", period),
                dtype=np.float64,
            )
            != -1.0
        )
        | (
            np.asarray(
                person("medicaid_ltss_gross_unearned_income_override", period),
                dtype=np.float64,
            )
            >= 0.0
        )
        | (
            np.asarray(
                person("medicaid_ltss_gross_earned_income_override", period),
                dtype=np.float64,
            )
            >= 0.0
        )
        | (gross_unearned_eff64 > 0.0)
        | (gross_earned64 > 0.0)
    )
    hi_partner_own_inc = np.asarray(
        person.marital_unit.sum(np.where(hi_row_has_own_inc, hi_net_sep64, 0.0)),
        dtype=np.float64,
    )
    hi_unexplained_rem = np.maximum(
        np.floor(np.round(cpl_shared_val, 6)) - hi_partner_own_inc, 0.0
    )
    hi_net_sep64 = np.where(
        is_cpl & cpl_any_shared & (~hi_row_has_own_inc),
        hi_unexplained_rem,
        hi_net_sep64,
    )
    cpl_dir_sum = np.asarray(
        person.marital_unit.sum(
            np.where(direct_sep_mask, direct_sep_ci64, hi_net_sep_calc)
        ),
        dtype=np.float64,
    )
    hi_net_cpl64 = np.where(
        cpl_any_shared,
        np.floor(np.round(cpl_shared_val, 6)),
        np.where(
            cpl_any_sep_dir,
            np.floor(np.round(cpl_dir_sum, 6)),
            hi_net_cpl_calc,
        ),
    )

    p_hi_fin = parameters(
        period
    ).gov.hhs.medicaid.eligibility.long_term_care.financial.hi
    p_hi_base = p_hi_fin.medically_needy
    hi_ocn_ind = np.full(
        person.count, float(p_hi_base.ocn_income_level), dtype=np.float64
    )
    hi_ocn_cpl = np.full(
        person.count, float(p_hi_base.ocn_income_level_couple), dtype=np.float64
    )
    hi_day = np.asarray(
        person("hi_medicaid_ltss_determination_day_of_month", period), dtype=int
    )
    if np.any(hi_day > 1):
        max_dom = calendar.monthrange(period.start.year, period.start.month)[1]
        for d_raw in sorted({int(d) for d in hi_day if d > 1}):
            d_eff = min(d_raw, max_dom)
            day_p = pe_periods.period(
                f"{period.start.year}-{period.start.month:02d}-{d_eff:02d}"
            )
            p_hi_d = parameters(
                day_p
            ).gov.hhs.medicaid.eligibility.long_term_care.financial.hi.medically_needy
            hi_ocn_ind = np.where(
                hi_day == d_raw, float(p_hi_d.ocn_income_level), hi_ocn_ind
            )
            hi_ocn_cpl = np.where(
                hi_day == d_raw, float(p_hi_d.ocn_income_level_couple), hi_ocn_cpl
            )
    hi_mnil_ind = float(p_hi_base.income_level)
    hi_mnil_cpl = float(p_hi_base.income_level_couple)

    # HAR § 17-1719-11.1(a)(1), (3) & CMS QUEST Integration STC Tables 2-3:
    # 100% HI FPL Optional Categorically Needy requires aged >= 65 (in the
    # eligibility month) or qualifying disability (blindness alone does not);
    # Mandatory Categorically Needy (HAR § 17-1719-11.1(a)(1)) covers aged,
    # blind, or disabled SSI recipients at the SSI standard.
    hi_ssi_h = (
        person.get_holder("ssi")
        if hi_sim is not None and "ssi" in hi_sim.tax_benefit_system.variables
        else None
    )
    hi_ssi_in_ps = (
        set(hi_ssi_h.get_input_periods(branch_name=hi_bn))
        & set(hi_ssi_h.get_known_periods(branch_name=hi_bn))
        if hi_ssi_h is not None
        else set()
    )
    hi_ssi_cash = np.zeros(person.count, dtype=bool)
    if period in hi_ssi_in_ps:
        hi_ssi_cash = hi_ssi_cash | (person("ssi", period) > 0)
    if period.this_year in hi_ssi_in_ps:
        hi_ssi_cash = hi_ssi_cash | (person("ssi", period.this_year) > 0)
    hi_ssi_elig_h = (
        person.get_holder("is_ssi_eligible")
        if hi_sim is not None
        and "is_ssi_eligible" in hi_sim.tax_benefit_system.variables
        else None
    )
    hi_ssi_elig_in_ps = (
        set(hi_ssi_elig_h.get_input_periods(branch_name=hi_bn))
        & set(hi_ssi_elig_h.get_known_periods(branch_name=hi_bn))
        if hi_ssi_elig_h is not None
        else set()
    )
    hi_explicit_ssi_elig = np.zeros(person.count, dtype=bool)
    if period in hi_ssi_elig_in_ps:
        hi_explicit_ssi_elig = hi_explicit_ssi_elig | np.asarray(
            person("is_ssi_eligible", period), dtype=bool
        )
    if period.this_year in hi_ssi_elig_in_ps:
        hi_explicit_ssi_elig = hi_explicit_ssi_elig | np.asarray(
            person("is_ssi_eligible", period.this_year), dtype=bool
        )
    # HAR §§ 17-1719-11(d), 17-1719-11.1(a)(1), 42 C.F.R. § 435.121(e)(5), (f)
    # (Batch 15 R10/R11/R12 P1 #6 & #7): Mandatory Categorically Needy covers
    # aged, blind, or disabled applicants receiving OR eligible for SSI/SSP
    # (including per-person calculated SSI eligibility even when an unrelated
    # applicant supplies explicit is_ssi_eligible), and SSI/SSP beneficiaries
    # plus their eligible aged, blind, or disabled spouses qualify for a
    # categorical spenddown to the SSI FBR standard ($994 ind / $1,491 couple)
    # after incurred medical expenses / facility care.
    hi_aged_or_disabled = (age_hi >= 65) | is_dis_hi
    hi_ssi_elig_row_exp = np.zeros(person.count, dtype=bool)
    _hi_se_has_period = (period in hi_ssi_elig_in_ps) or (
        period.this_year in hi_ssi_elig_in_ps
    )
    if _hi_se_has_period and hi_sim is not None:
        _se_rt_rec = getattr(hi_ssi_elig_h, "_ltss_set_inputs", None)
        _se_rt_cov = bool(
            _se_rt_rec
            and any(
                e[0] == hi_bn
                and e[1].start <= period.stop
                and e[1].stop >= period.start
                for e in _se_rt_rec
            )
        )
        if _se_rt_cov:
            hi_ssi_elig_row_exp = np.ones(person.count, dtype=bool)
        else:
            _sit_se = (
                getattr(hi_sim, "situation_input", None)
                or getattr(hi_sim, "input_situation", None)
                or getattr(hi_sim, "_ltss_builder_input", None)
            )
            _ppl_se = _sit_se.get("people") if isinstance(_sit_se, dict) else None
            if isinstance(_ppl_se, dict) and len(_ppl_se) > 0:

                def _has_se_for_p(pd_o):
                    if not isinstance(pd_o, dict) or "is_ssi_eligible" not in pd_o:
                        return False
                    _sv = pd_o["is_ssi_eligible"]
                    if not isinstance(_sv, dict):
                        return True
                    for _pk_s in _sv:
                        try:
                            _pk_o = pe_periods.period(str(_pk_s))
                            if (
                                _pk_o.start <= period.stop
                                and _pk_o.stop >= period.start
                            ):
                                return True
                        except Exception:
                            return True
                    return False

                _pids_se = list(_ppl_se.keys())
                if len(_pids_se) == person.count:
                    for _i_s, _pid_s in enumerate(_pids_se):
                        if _has_se_for_p(_ppl_se.get(_pid_s)):
                            hi_ssi_elig_row_exp[_i_s] = True
                elif person.count % len(_pids_se) == 0:
                    _base_se = np.array(
                        [_has_se_for_p(_ppl_se.get(_pid_s)) for _pid_s in _pids_se],
                        dtype=bool,
                    )
                    hi_ssi_elig_row_exp = np.tile(
                        _base_se, person.count // len(_pids_se)
                    )
                else:
                    hi_ssi_elig_row_exp = np.ones(person.count, dtype=bool)
                _axes_se = _sit_se.get("axes") if isinstance(_sit_se, dict) else None
                if isinstance(_axes_se, (list, tuple)):
                    import operator as _op_se

                    _nb_se = len(_pids_se)
                    for _dim_s in _axes_se:
                        if not isinstance(_dim_s, (list, tuple)):
                            continue
                        for _ax_s in _dim_s:
                            if (
                                isinstance(_ax_s, dict)
                                and str(_ax_s.get("name", "")) == "is_ssi_eligible"
                            ):
                                _ax_p_s = _ax_s.get("period")
                                if _ax_p_s is not None:
                                    try:
                                        _ax_po = pe_periods.period(str(_ax_p_s))
                                        if (
                                            _ax_po.start > period.stop
                                            or _ax_po.stop < period.start
                                        ):
                                            continue
                                    except Exception:
                                        pass
                                try:
                                    _ax_i_s = _op_se.index(_ax_s.get("index", 0))
                                except TypeError:
                                    _ax_i_s = 0
                                hi_ssi_elig_row_exp[_ax_i_s::_nb_se] = True
            else:
                hi_ssi_elig_row_exp = np.ones(person.count, dtype=bool)
    hi_explicit_ssi_elig = hi_explicit_ssi_elig & hi_ssi_elig_row_exp
    hi_calc_ssi_elig = np.zeros(person.count, dtype=bool)
    hi_explicit_ssi_elig_false = np.zeros(person.count, dtype=bool)
    if period in hi_ssi_elig_in_ps:
        hi_explicit_ssi_elig_false |= (
            ~np.asarray(person("is_ssi_eligible", period), dtype=bool)
        ) & hi_ssi_elig_row_exp
    if period.this_year in hi_ssi_elig_in_ps:
        hi_explicit_ssi_elig_false |= (
            ~np.asarray(person("is_ssi_eligible", period.this_year), dtype=bool)
        ) & hi_ssi_elig_row_exp
    if hi_sim is not None and "is_ssi_eligible" in hi_sim.tax_benefit_system.variables:
        hi_calc_ssi_elig = np.asarray(person("is_ssi_eligible", period), dtype=bool)
        if np.any(~hi_ssi_elig_row_exp):
            _hi_imm_v = person("immigration_status", period)
            _hi_meets_imm = np.asarray(
                person("is_ssi_qualified_noncitizen", period), dtype=bool
            ) | (_hi_imm_v == _hi_imm_v.possible_values.CITIZEN)
            _hi_ssi_res_ok = np.asarray(
                person("meets_ssi_resource_test", period), dtype=bool
            )
            hi_calc_ssi_elig = hi_calc_ssi_elig | (
                (~hi_ssi_elig_row_exp)
                & (hi_aged_or_disabled | is_blind_hi)
                & _hi_ssi_res_ok
                & _hi_meets_imm
            )
        hi_calc_ssi_elig = hi_calc_ssi_elig & (~hi_explicit_ssi_elig_false)
    hi_oss_elig = (
        np.asarray(person("hi_oss_eligible", period), dtype=bool)
        if hi_sim is not None
        and "hi_oss_eligible" in hi_sim.tax_benefit_system.variables
        else np.zeros(person.count, dtype=bool)
    )
    hi_is_ssi_beneficiary = (
        receives_ssi_for_period(person, period, branch_name=hi_bn)
        | (person("medicaid_ltss_ssi_income", period) > 0)
        | hi_ssi_cash
        | hi_oss_elig
        | (hi_oss_amt > 0.0)
    )
    hi_mu_has_ssi_beneficiary = np.asarray(
        person.marital_unit.any(hi_is_ssi_beneficiary), dtype=bool
    )
    hi_is_ssi_recip = hi_is_ssi_beneficiary | hi_explicit_ssi_elig | hi_calc_ssi_elig
    hi_ssi_fbr_ind = float(parameters(period).gov.ssa.ssi.amount.individual)
    hi_ssi_fbr_cpl = float(parameters(period).gov.ssa.ssi.amount.couple)
    hi_mcn_qual_sep = hi_is_ssi_recip & (hi_aged_or_disabled | is_blind_hi)
    hi_cat_sd_qual_sep = (hi_is_ssi_beneficiary | hi_mu_has_ssi_beneficiary) & (
        hi_aged_or_disabled | is_blind_hi
    )
    hi_cat_sd_qual_cpl = np.asarray(
        person.marital_unit.all(hi_cat_sd_qual_sep), dtype=bool
    )
    hi_mcn_ok_sep = hi_mcn_qual_sep & (
        np.round(hi_net_sep64, 6) <= np.round(hi_ssi_fbr_ind, 6)
    )
    hi_mcn_ok_cpl = np.asarray(person.marital_unit.all(hi_mcn_qual_sep), dtype=bool) & (
        np.round(hi_net_cpl64, 6) <= np.round(hi_ssi_fbr_cpl, 6)
    )
    hi_eff_sd_lim_sep = np.where(hi_cat_sd_qual_sep, hi_ssi_fbr_ind, hi_mnil_ind)
    hi_eff_sd_lim_cpl = np.where(hi_cat_sd_qual_cpl, hi_ssi_fbr_cpl, hi_mnil_cpl)
    hi_ocn_ok_sep = (
        hi_aged_or_disabled & (np.round(hi_net_sep64, 6) <= np.round(hi_ocn_ind, 6))
    ) | hi_mcn_ok_sep
    hi_ocn_ok_cpl = (
        hi_aged_or_disabled & (np.round(hi_net_cpl64, 6) <= np.round(hi_ocn_cpl, 6))
    ) | hi_mcn_ok_cpl

    # Approved SPA HI-19-0001 p. 12: for a same-room couple (assistance unit
    # size 2), make ONE coherent couple-level decision (same for both spouses)
    # selecting the MORE ADVANTAGEOUS of joint (couple) vs. separate
    # (individual) treatment across income and resources — maximizing eligible
    # spouses, then minimizing total spenddown ($0 for OCN). Read non-carried
    # single-month care and expenses with float64 precision residuals.

    hi_use_sep = np.zeros(person.count, dtype=bool)
    hi_own_res64_out = np.zeros(person.count, dtype=np.float64)
    hi_joint_res64_out = np.zeros(person.count, dtype=np.float64)
    if np.any(is_cpl | hi_cat_sd_qual_sep):
        hi_hosp = np.asarray(
            person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
        )
        hi_coc_own = np.where(
            hi_hosp,
            0.0,
            _hi_single_month_with_res64(
                "medicaid_ltss_cost_of_care",
                "medicaid_ltss_cost_of_care_precision_residual",
                "medicaid_ltss_cost_of_care_explicit_marker",
            ),
        )
        hi_inc_fac_own = _hi_single_month_with_res64(
            "medicaid_ltss_incurred_facility_care_expenses",
            "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
            "medicaid_ltss_incurred_facility_care_expenses_explicit_marker",
        )
        hi_coc_own = np.where(hi_inc_fac_own > 0.0, hi_inc_fac_own, hi_coc_own)
        hi_exp_own = _hi_single_month_with_res64(
            "medicaid_ltss_medically_needy_expenses",
            "medicaid_ltss_medically_needy_expenses_precision_residual",
            "medicaid_ltss_medically_needy_expenses_explicit_marker",
        )
        hi_off_own = hi_coc_own + hi_exp_own
        hi_off_cpl = np.asarray(person.marital_unit.sum(hi_off_own), dtype=np.float64)
        hi_mcn_sd_ok_sep = hi_cat_sd_qual_sep & (
            np.round(np.maximum(hi_net_sep64 - hi_ssi_fbr_ind, 0.0), 6)
            <= np.round(hi_off_own, 6)
        )
        hi_mcn_sd_ok_cpl = hi_cat_sd_qual_cpl & (
            np.round(np.maximum(hi_net_cpl64 - hi_ssi_fbr_cpl, 0.0), 6)
            <= np.round(hi_off_cpl, 6)
        )
        hi_ocn_ok_sep = hi_ocn_ok_sep | hi_mcn_sd_ok_sep
        hi_ocn_ok_cpl = hi_ocn_ok_cpl | hi_mcn_sd_ok_cpl
        if np.any(is_cpl):
            hi_mn_ok_sep = np.round(
                np.maximum(hi_net_sep64 - hi_eff_sd_lim_sep, 0.0), 6
            ) <= np.round(hi_off_own, 6)
            hi_mn_ok_cpl = np.round(
                np.maximum(hi_net_cpl64 - hi_eff_sd_lim_cpl, 0.0), 6
            ) <= np.round(hi_off_cpl, 6)
            hi_inc_ok_sep = hi_ocn_ok_sep | hi_mn_ok_sep
            hi_inc_ok_cpl = hi_ocn_ok_cpl | hi_mn_ok_cpl

            own_res64, joint_res64 = _resolve_couple_ind_and_joint_resources64(
                person, period, branch_name=hi_bn
            )
            hi_own_res64_out = own_res64
            hi_joint_res64_out = joint_res64
            hi_res_lim_ind = float(p_hi_fin.resources.individual)
            hi_res_lim_cpl = float(p_hi_fin.resources.couple)
            hi_res_ok_sep = np.round(own_res64, 6) <= np.round(hi_res_lim_ind, 6)
            hi_res_ok_cpl = np.round(joint_res64, 6) <= np.round(hi_res_lim_cpl, 6)

            joint_full_ok = hi_inc_ok_cpl & hi_res_ok_cpl
            sep_full_ok = hi_inc_ok_sep & hi_res_ok_sep
            joint_elig_cnt = np.asarray(
                person.marital_unit.sum(joint_full_ok.astype(np.int64)), dtype=np.int64
            )
            sep_elig_cnt = np.asarray(
                person.marital_unit.sum(sep_full_ok.astype(np.int64)), dtype=np.int64
            )
            hi_sep_sd_own = np.where(
                hi_ocn_ok_sep, 0.0, np.maximum(hi_net_sep64 - hi_eff_sd_lim_sep, 0.0)
            )
            hi_cpl_sd_own = np.where(
                hi_ocn_ok_cpl, 0.0, np.maximum(hi_net_cpl64 - hi_eff_sd_lim_cpl, 0.0)
            )
            sep_tot_sd = np.asarray(
                person.marital_unit.sum(hi_sep_sd_own), dtype=np.float64
            )
            joint_tot_sd = np.asarray(
                person.marital_unit.max(hi_cpl_sd_own), dtype=np.float64
            )
            hi_use_sep = is_cpl & (
                (sep_elig_cnt > joint_elig_cnt)
                | (
                    (sep_elig_cnt == joint_elig_cnt)
                    & (sep_tot_sd < joint_tot_sd - 1e-6)
                )
            )

    eff_cpl = is_cpl & (~hi_use_sep)
    hi_net64 = np.where(eff_cpl, hi_net_cpl64, hi_net_sep64)
    hi_ocn_lim = np.where(eff_cpl, hi_ocn_cpl, hi_ocn_ind)
    hi_mnil_lim = np.where(eff_cpl, hi_eff_sd_lim_cpl, hi_eff_sd_lim_sep)
    hi_ocn_ok = np.where(eff_cpl, hi_ocn_ok_cpl, hi_ocn_ok_sep)
    return {
        "hi_net64": hi_net64,
        "hi_ocn_lim": hi_ocn_lim,
        "hi_mnil_lim": hi_mnil_lim,
        "hi_ocn_ok": hi_ocn_ok,
        "hi_au_size": hi_au_size,
        "hi_use_sep": hi_use_sep,
        "hi_own_res64": hi_own_res64_out,
        "hi_joint_res64": hi_joint_res64_out,
    }


def compute_vt_couple_budgets64(person, period, parameters, include_mmmna=True):
    """Coherent Vermont institutional group-of-1 vs. optional group-of-2
    budgets (HBEE §§ 8.05(k)(3), 24.04, 29.04(d)(4), 29.14(b),(g), 30.02(c)).

    - Deducts own-capped IRWE before halving and own-capped BWE after halving
      in BOTH individual and couple budgets (HBEE §§ 29.14(b), (g)).
    - Avoids double-counting identical aggregate medicaid_ltss_countable_income
      supplied on both rows of a 2-person couple.
    - Applies the optional group-of-2 couple budget ONLY when it works to the
      couple's advantage (HBEE § 29.04(d)(4)): maximizes eligible spouses
      across income & resources, then strictly lower total spenddown,
      defaulting to group-of-1 otherwise.
    """
    from policyengine_us.tools.ltss_mn_inputs import (
        compute_ltss_month_age,
        eval_reformed_sparse_var_core,
        is_var_abolished,
    )
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_financial_pathway import (
        ssdi_active_in_period,
    )

    vt_sim = getattr(person, "simulation", None)
    vt_bn = getattr(vt_sim, "branch_name", "default")
    vt_au_size = np.asarray(
        person("medicaid_ltss_non_delaware_assistance_unit_size", period), dtype=int
    )
    vt_has_cs = np.asarray(
        person("medicaid_ltss_has_community_spouse", period), dtype=bool
    ) & (vt_au_size != 2)
    vt_is_cpl = (
        (vt_au_size == 2)
        & (~vt_has_cs)
        & (np.asarray(person.marital_unit.nb_persons(), dtype=int) == 2)
    )

    def _vt_val_with_res(v_name, r_name, rep_r_name=None):
        v_raw = np.asarray(person(v_name, period), dtype=np.float64)
        r_raw = np.asarray(person(r_name, period), dtype=np.float64)
        if rep_r_name is not None:
            rr = np.asarray(person(rep_r_name, period), dtype=np.float64)
            r_raw = np.where(r_raw != 0.0, r_raw, rr)
        return np.maximum(
            np.where(r_raw != 0.0, v_raw + r_raw, _hi_recover_cents64(v_raw)), 0.0
        )

    def _vt_single_month_val(v_name, r_name, mk_name):
        val64 = _vt_val_with_res(v_name, r_name)
        if vt_sim is None:
            return val64
        v_obj = vt_sim.tax_benefit_system.variables.get(v_name)
        if v_obj is not None and (
            v_obj.get_formula(period) is not None
            or bool(getattr(v_obj, "adds", None))
            or bool(getattr(v_obj, "subtracts", None))
        ):
            return val64
        vh = person.get_holder(v_name)
        in_ps = vh.get_input_periods(branch_name=vt_bn) if vh is not None else ()
        if period not in in_ps and period.this_year not in in_ps:
            return np.zeros(person.count, dtype=np.float64)
        if mk_name in vt_sim.tax_benefit_system.variables:
            mk_h = person.get_holder(mk_name)
            if mk_h is not None and period in mk_h.get_input_periods(branch_name=vt_bn):
                mk_a = np.asarray(person(mk_name, period), dtype=bool)
                if np.any(mk_a):
                    return np.where(mk_a, val64, 0.0)
        return val64

    gross_u64 = _vt_val_with_res(
        "medicaid_ltss_gross_unearned_income",
        "medicaid_ltss_gross_unearned_income_precision_residual",
        "medicaid_ltss_reported_gross_unearned_income_precision_residual",
    )
    gross_e64 = _vt_val_with_res(
        "medicaid_ltss_gross_earned_income",
        "medicaid_ltss_gross_earned_income_precision_residual",
        "medicaid_ltss_reported_gross_earned_income_precision_residual",
    )
    # Check for direct aggregate medicaid_ltss_countable_income / override / reform
    agg_ci_mask = np.zeros(person.count, dtype=bool)
    agg_ci64 = np.zeros(person.count, dtype=np.float64)
    ind_ov_mask = np.zeros(person.count, dtype=bool)
    ind_ov64 = np.zeros(person.count, dtype=np.float64)
    ov_ind = np.asarray(
        person("medicaid_ltss_individual_countable_income_override", period),
        dtype=np.float64,
    )
    ov_ind_r = np.asarray(
        person("medicaid_ltss_individual_countable_income_precision_residual", period),
        dtype=np.float64,
    )
    if np.any(ov_ind >= 0.0):
        ind_ov64 = np.where(
            ov_ind >= 0.0,
            np.maximum(
                np.where(
                    ov_ind_r != 0.0, ov_ind + ov_ind_r, _hi_recover_cents64(ov_ind)
                ),
                0.0,
            ),
            ind_ov64,
        )
        ind_ov_mask = ind_ov_mask | (ov_ind >= 0.0)
    if vt_sim is not None:
        ind_h = person.get_holder("medicaid_ltss_individual_countable_income")
        if ind_h is not None and period in ind_h.get_input_periods(branch_name=vt_bn):
            mk = np.asarray(
                person(
                    "medicaid_ltss_individual_countable_income_explicit_marker", period
                ),
                dtype=bool,
            )
            use_m = mk if np.any(mk) else np.ones(person.count, dtype=bool)
            v = _vt_val_with_res(
                "medicaid_ltss_individual_countable_income",
                "medicaid_ltss_individual_countable_income_precision_residual",
            )
            ind_ov64 = np.where(use_m, v, ind_ov64)
            ind_ov_mask = ind_ov_mask | use_m
        ref_ci = eval_reformed_sparse_var_core(
            person,
            period,
            parameters,
            "medicaid_ltss_countable_income",
            branch_name=vt_bn,
        )
        if ref_ci is not None:
            agg_ci64 = np.maximum(np.asarray(ref_ci, dtype=np.float64), 0.0)
            agg_ci_mask = np.ones(person.count, dtype=bool)
        ci_h = person.get_holder("medicaid_ltss_countable_income")
        if ci_h is not None and period in ci_h.get_input_periods(branch_name=vt_bn):
            mk = np.asarray(
                person("medicaid_ltss_countable_income_explicit_marker", period),
                dtype=bool,
            )
            use_m = mk if np.any(mk) else np.ones(person.count, dtype=bool)
            v = _vt_val_with_res(
                "medicaid_ltss_countable_income",
                "medicaid_ltss_countable_income_precision_residual",
            )
            agg_ci64 = np.where(use_m, v, agg_ci64)
            agg_ci_mask = agg_ci_mask | use_m
    ov_ci = np.asarray(
        person("medicaid_ltss_countable_income_override", period), dtype=np.float64
    )
    ov_ci_r = np.asarray(
        person("medicaid_ltss_countable_income_override_precision_residual", period),
        dtype=np.float64,
    )
    if np.any(ov_ci >= 0.0):
        agg_ci64 = np.where(
            ov_ci >= 0.0,
            np.maximum(
                np.where(ov_ci_r != 0.0, ov_ci + ov_ci_r, _hi_recover_cents64(ov_ci)),
                0.0,
            ),
            agg_ci64,
        )
        agg_ci_mask = agg_ci_mask | (ov_ci >= 0.0)

    # Detect identical aggregate couple input on both rows of a VT couple so it
    # is NOT double-counted as 2 * agg_ci64 (P2 #2), while preserving explicitly
    # supplied separate individual amounts (`ind_ov_mask` or reported gross
    # streams) for the separate budget when the joint test fails (R4 P1 #8).
    agg_min = np.asarray(person.marital_unit.min(agg_ci64), dtype=np.float64)
    agg_max = np.asarray(person.marital_unit.max(agg_ci64), dtype=np.float64)
    cpl_same_agg = (
        vt_is_cpl
        & np.asarray(person.marital_unit.all(agg_ci_mask), dtype=bool)
        & ((agg_max - agg_min) <= 1e-4)
    )
    vt_has_rep_stream = (
        (
            np.asarray(
                person("medicaid_ltss_reported_gross_unearned_income", period),
                dtype=np.float64,
            )
            != -1.0
        )
        | (
            np.asarray(
                person("medicaid_ltss_reported_gross_earned_income", period),
                dtype=np.float64,
            )
            != -1.0
        )
        | (
            np.asarray(
                person("medicaid_ltss_gross_unearned_income_override", period),
                dtype=np.float64,
            )
            >= 0.0
        )
        | (
            np.asarray(
                person("medicaid_ltss_gross_earned_income_override", period),
                dtype=np.float64,
            )
            >= 0.0
        )
    )

    # Pub. L. 103-286, 20 C.F.R. § 416.1103(b)(1), HBEE §§ 29.13, 29.14(b), (g),
    # CMS-approved SPA VT-24-0010 pp. 51-52, & 20 C.F.R. §§ 416.1112, 416.1124
    # (conflict us-vt:medicaid-ltss-needs-based-income-general-exclusion):
    # deduct federally excluded non-income receipts (e.g. Nazi persecution
    # compensation) and VA Aid & Attendance BEFORE comparing gross income
    # against the 300% institutional income cap AND before MN budgeting; apply
    # single-month state/local needs-based assistance and SSI quarterly
    # infrequent/irregular exclusions ($60 unearned / $30 earned per quarter),
    # restrict the SSI general exclusion strictly to non-needs-based income,
    # read SSI exclusion parameters dynamically from parameters(period), and
    # deduct own-capped IRWE before halving and own-capped BWE after halving.
    vt_va_aa = _hi_recover_cents64(
        max_(person("medicaid_ltss_va_aid_and_attendance_income", period), 0)
    )
    vt_fed_ni = _hi_recover_cents64(
        max_(person("medicaid_ltss_excluded_non_income", period), 0)
    )
    vt_u_base = np.maximum(gross_u64 - vt_va_aa - vt_fed_ni, 0.0)

    # Batch 15 R11 P1 #4: Detect identifiable own annual/excluded income even
    # when exclusions (e.g. VA Aid & Attendance) reduce vt_u_base to $0 so
    # Spouse 1 receives $0 own countable income rather than the shared total.
    vt_row_has_own_inc = (
        ind_ov_mask
        | vt_has_rep_stream
        | (gross_u64 > 0.0)
        | (vt_va_aa > 0.0)
        | (vt_fed_ni > 0.0)
        | (gross_e64 > 0.0)
    )
    vt_ind_gross_own = np.where(
        ind_ov_mask,
        ind_ov64,
        vt_u_base + gross_e64,
    )
    vt_partner_own_gross = np.asarray(
        person.marital_unit.sum(np.where(vt_row_has_own_inc, vt_ind_gross_own, 0.0)),
        dtype=np.float64,
    )
    vt_unexplained_gross = np.maximum(agg_ci64 - vt_partner_own_gross, 0.0)
    ind_gross64 = np.where(
        cpl_same_agg & ind_ov_mask,
        ind_ov64,
        np.where(
            cpl_same_agg & vt_row_has_own_inc,
            vt_u_base + gross_e64,
            np.where(
                cpl_same_agg & (~vt_row_has_own_inc),
                vt_unexplained_gross,
                np.where(
                    agg_ci_mask,
                    agg_ci64,
                    np.where(ind_ov_mask, ind_ov64, vt_u_base + gross_e64),
                ),
            ),
        ),
    )
    cpl_gross64 = np.where(
        cpl_same_agg,
        agg_ci64,
        np.asarray(person.marital_unit.sum(ind_gross64), dtype=np.float64),
    )

    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_financial_pathway import (
        ssdi_active_in_period as _vt_ssdi_active,
    )

    vt_sl_nb_raw = _vt_single_month_val(
        "medicaid_ltss_state_local_needs_based_assistance",
        "medicaid_ltss_state_local_needs_based_assistance_precision_residual",
        "medicaid_ltss_state_local_needs_based_assistance_explicit_marker",
    )
    vt_sl_nb = np.minimum(vt_sl_nb_raw, vt_u_base)
    vt_u_after_sl = np.maximum(vt_u_base - vt_sl_nb, 0.0)
    vt_nb_raw = _hi_recover_cents64(
        max_(person("medicaid_ltss_qit_adjusted_needs_based_income", period), 0)
    )
    vt_nb_bar = np.maximum(vt_nb_raw - vt_sl_nb, 0.0)

    # SPA VT-24-0010 p. 52 & 20 C.F.R. §§ 416.1124(c)(6), 416.1112(c)(2):
    # SSI quarterly infrequent/irregular income exclusions ($60 unearned /
    # $30 earned per calendar quarter, parameterized).
    vt_ssi_ex = parameters(period).gov.ssa.ssi.income.exclusions
    vt_gen_ex = float(vt_ssi_ex.general)
    vt_earn_ex = float(vt_ssi_ex.earned)
    vt_keep_share = 1.0 - float(vt_ssi_ex.earned_share)
    vt_infreq_u_cap = float(vt_ssi_ex.infrequent_or_irregular.unearned_quarterly_cap)
    vt_infreq_e_cap = float(vt_ssi_ex.infrequent_or_irregular.earned_quarterly_cap)
    vt_q_start_m = ((period.start.month - 1) // 3) * 3 + 1
    vt_qu_used = np.zeros(person.count, dtype=np.float64)
    vt_qe_used = np.zeros(person.count, dtype=np.float64)
    vt_cqu_used = np.zeros(person.count, dtype=np.float64)
    vt_cqe_used = np.zeros(person.count, dtype=np.float64)
    for vt_qm in range(vt_q_start_m, period.start.month):
        vt_qp = period.offset(vt_qm - period.start.month, "month")
        vt_qex = parameters(vt_qp).gov.ssa.ssi.income.exclusions
        vt_qu_cap = float(vt_qex.infrequent_or_irregular.unearned_quarterly_cap)
        vt_qe_cap = float(vt_qex.infrequent_or_irregular.earned_quarterly_cap)
        vt_qu_cand = _hi_recover_cents64(
            max_(
                person("medicaid_ltss_infrequent_or_irregular_unearned_income", vt_qp),
                0,
            )
        )
        vt_qe_cand = _hi_recover_cents64(
            max_(
                person("medicaid_ltss_infrequent_or_irregular_earned_income", vt_qp), 0
            )
        )
        vt_qu_used = vt_qu_used + np.minimum(
            vt_qu_cand, np.maximum(vt_qu_cap - vt_qu_used, 0.0)
        )
        vt_qe_used = vt_qe_used + np.minimum(
            vt_qe_cand, np.maximum(vt_qe_cap - vt_qe_used, 0.0)
        )
        vt_cqu_cand = np.asarray(person.marital_unit.sum(vt_qu_cand), dtype=np.float64)
        vt_cqe_cand = np.asarray(person.marital_unit.sum(vt_qe_cand), dtype=np.float64)
        vt_cqu_used = vt_cqu_used + np.minimum(
            vt_cqu_cand, np.maximum(vt_qu_cap - vt_cqu_used, 0.0)
        )
        vt_cqe_used = vt_cqe_used + np.minimum(
            vt_cqe_cand, np.maximum(vt_qe_cap - vt_cqe_used, 0.0)
        )
    vt_cur_infreq_u_cand = _hi_recover_cents64(
        max_(person("medicaid_ltss_infrequent_or_irregular_unearned_income", period), 0)
    )
    vt_cur_cash_gifts = _hi_recover_cents64(
        max_(person("vt_medicaid_ltss_infrequent_cash_gifts", period), 0)
    )
    vt_cur_infreq_e_cand = _hi_recover_cents64(
        max_(person("medicaid_ltss_infrequent_or_irregular_earned_income", period), 0)
    )
    # Batch 15 R11 P1 #3 (CMS-approved SPA VT-24-0010 p. 52 & HBEE § 29.13):
    # Vermont excludes infrequent/irregular cash contributions or gifts IN FULL
    # (vt_medicaid_ltss_infrequent_cash_gifts, no $60 cap), while other
    # infrequent/irregular unearned income (e.g. royalties) remains subject to
    # the federal SSI $60 quarterly cap (and earned keeps the $30 cap).
    vt_cash_gift_i = np.minimum(vt_cur_cash_gifts, vt_u_after_sl)
    vt_u_after_cg = np.maximum(vt_u_after_sl - vt_cash_gift_i, 0.0)
    vt_infreq_u_i = np.minimum(
        np.minimum(vt_cur_infreq_u_cand, vt_u_after_cg),
        np.maximum(vt_infreq_u_cap - vt_qu_used, 0.0),
    )
    vt_infreq_e_i = np.minimum(
        np.minimum(vt_cur_infreq_e_cand, gross_e64),
        np.maximum(vt_infreq_e_cap - vt_qe_used, 0.0),
    )
    vt_u_excl = np.maximum(vt_u_after_cg - vt_infreq_u_i, 0.0)
    vt_e_excl = np.maximum(gross_e64 - vt_infreq_e_i, 0.0)

    age_vt, _ = compute_ltss_month_age(person, period, branch_name=vt_bn)
    is_blind_vt = np.asarray(person("is_blind", period.this_year), dtype=bool)
    is_dis_vt = (
        np.asarray(person("is_ssi_disabled", period.this_year), dtype=bool)
        | np.asarray(person("is_disabled", period.this_year), dtype=bool)
        | np.asarray(
            person("meets_ssi_disability_criteria", period.this_year), dtype=bool
        )
        | _vt_ssdi_active(person, period)
    )
    irwe_elig_vt = (
        is_dis_vt
        & (~is_blind_vt)
        & (
            (age_vt < 65)
            | np.asarray(
                person(
                    "medicaid_ltss_received_disability_payments_before_age_65", period
                ),
                dtype=bool,
            )
        )
    )
    own_irwe_vt = np.where(
        irwe_elig_vt,
        np.minimum(
            _hi_recover_cents64(
                max_(
                    person("medicaid_ltss_impairment_related_work_expenses", period), 0
                )
            ),
            vt_e_excl,
        ),
        0.0,
    )
    bwe_elig_vt = is_blind_vt & (
        (age_vt < 65)
        | np.asarray(
            person("medicaid_ltss_received_blind_payments_before_age_65", period),
            dtype=bool,
        )
    )
    raw_bwe_vt = np.where(
        bwe_elig_vt,
        _hi_recover_cents64(
            max_(person("medicaid_ltss_blind_work_expenses", period), 0)
        ),
        0.0,
    )
    own_bwe_cap_vt = np.minimum(
        raw_bwe_vt, vt_keep_share * np.maximum(vt_e_excl - own_irwe_vt, 0.0)
    )

    # Individual MN net income (before PNA/CSMA/allocations):
    gen_u_i = np.minimum(np.maximum(vt_u_excl - vt_nb_bar, 0.0), vt_gen_ex)
    u_rem_i = np.maximum(vt_u_excl - gen_u_i, 0.0)
    un20_i = np.maximum(vt_gen_ex - gen_u_i, 0.0)
    e_half_i = vt_keep_share * np.maximum(
        vt_e_excl - un20_i - vt_earn_ex - own_irwe_vt, 0.0
    )
    e_rem_i = np.maximum(e_half_i - np.minimum(raw_bwe_vt, e_half_i), 0.0)
    vt_ind_mn_own = np.where(ind_ov_mask, ind_ov64, u_rem_i + e_rem_i)
    vt_partner_own_mn = np.asarray(
        person.marital_unit.sum(np.where(vt_row_has_own_inc, vt_ind_mn_own, 0.0)),
        dtype=np.float64,
    )
    vt_unexplained_mn = np.maximum(agg_ci64 - vt_partner_own_mn, 0.0)
    ind_mn_ci64 = np.where(
        cpl_same_agg & ind_ov_mask,
        ind_ov64,
        np.where(
            cpl_same_agg & vt_row_has_own_inc,
            u_rem_i + e_rem_i,
            np.where(
                cpl_same_agg & (~vt_row_has_own_inc),
                vt_unexplained_mn,
                np.where(
                    agg_ci_mask,
                    agg_ci64,
                    np.where(ind_ov_mask, ind_ov64, u_rem_i + e_rem_i),
                ),
            ),
        ),
    )

    # Couple MN net income (ONE general exclusion, ONE earned exclusion, full
    # VT SPA VT-24-0010 p. 52 infrequent/irregular cash-gift exclusion, ONE
    # quarterly earned infrequent/irregular cap, sum of own-capped IRWE before
    # halving, sum of own-capped BWE after halving):
    cpl_u_raw = np.asarray(person.marital_unit.sum(vt_u_after_sl), dtype=np.float64)
    cpl_e_raw = np.asarray(person.marital_unit.sum(gross_e64), dtype=np.float64)
    cpl_cash_gifts = np.minimum(
        np.asarray(person.marital_unit.sum(vt_cur_cash_gifts), dtype=np.float64),
        cpl_u_raw,
    )
    cpl_u_after_cg = np.maximum(cpl_u_raw - cpl_cash_gifts, 0.0)
    cpl_infreq_u = np.minimum(
        np.minimum(
            np.asarray(person.marital_unit.sum(vt_cur_infreq_u_cand), dtype=np.float64),
            cpl_u_after_cg,
        ),
        np.maximum(vt_infreq_u_cap - vt_cqu_used, 0.0),
    )
    cpl_infreq_e = np.minimum(
        np.minimum(
            np.asarray(person.marital_unit.sum(vt_cur_infreq_e_cand), dtype=np.float64),
            cpl_e_raw,
        ),
        np.maximum(vt_infreq_e_cap - vt_cqe_used, 0.0),
    )
    cpl_u = np.maximum(cpl_u_after_cg - cpl_infreq_u, 0.0)
    cpl_nb_bar = np.asarray(person.marital_unit.sum(vt_nb_bar), dtype=np.float64)
    cpl_e = np.maximum(cpl_e_raw - cpl_infreq_e, 0.0)
    cpl_irwe = np.asarray(person.marital_unit.sum(own_irwe_vt), dtype=np.float64)
    cpl_bwe = np.asarray(person.marital_unit.sum(own_bwe_cap_vt), dtype=np.float64)
    gen_u_c = np.minimum(np.maximum(cpl_u - cpl_nb_bar, 0.0), vt_gen_ex)
    u_rem_c = np.maximum(cpl_u - gen_u_c, 0.0)
    un20_c = np.maximum(vt_gen_ex - gen_u_c, 0.0)
    e_half_c = vt_keep_share * np.maximum(cpl_e - un20_c - vt_earn_ex - cpl_irwe, 0.0)
    e_rem_c = np.maximum(e_half_c - cpl_bwe, 0.0)
    cpl_any_ov = np.asarray(
        person.marital_unit.any(agg_ci_mask | ind_ov_mask), dtype=bool
    )
    cpl_mn_ci64 = np.where(
        cpl_same_agg,
        agg_ci64,
        np.where(
            cpl_any_ov,
            np.asarray(person.marital_unit.sum(ind_mn_ci64), dtype=np.float64),
            u_rem_c + e_rem_c,
        ),
    )

    p_vt = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial.vt
    fbr_ind = float(parameters(period).gov.ssa.ssi.amount.individual)
    vt_sil_ind = float(p_vt.special_income_limit.rate) * fbr_ind
    vt_sil_cpl = vt_sil_ind * 2.0
    vt_chitt = np.asarray(
        person("vt_medicaid_ltss_in_chittenden_county", period), dtype=bool
    )
    vt_pil = np.where(
        vt_chitt,
        float(p_vt.medically_needy.income_level.chittenden),
        float(p_vt.medically_needy.income_level.outside_chittenden),
    )
    vt_pna_ind = float(p_vt.medically_needy.personal_needs_allowance)
    vt_pna_cpl = float(p_vt.medically_needy.personal_needs_allowance_couple)
    vt_cs_inc = _hi_recover_cents64(
        person("medicaid_ltss_community_spouse_countable_income", period)
    )
    vt_mmmna = (
        _hi_recover_cents64(max_(person("medicaid_ltss_mmmna", period), 0))
        if (include_mmmna and np.any(vt_has_cs))
        else np.zeros(person.count, dtype=np.float64)
    )
    vt_raw_csma = np.where(
        vt_has_cs & (vt_cs_inc >= 0.0), np.maximum(vt_mmmna - vt_cs_inc, 0.0), 0.0
    )
    vt_made_avail = _hi_recover_cents64(
        person("medicaid_ltss_income_made_available_to_spouse", period)
    )
    vt_csma = np.where(
        vt_made_avail >= 0.0,
        np.minimum(vt_raw_csma, np.maximum(vt_made_avail, 0.0)),
        vt_raw_csma,
    )
    vt_alloc = _hi_recover_cents64(
        max_(person("vt_medicaid_ltss_institutional_allocations", period), 0)
    )
    ind_tot_alloc = vt_pna_ind + vt_csma + vt_alloc
    cpl_tot_alloc = vt_pna_cpl + np.asarray(
        person.marital_unit.sum(vt_alloc), dtype=np.float64
    )

    vt_hosp = np.asarray(
        person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
    )
    vt_coc = np.where(
        vt_hosp,
        0.0,
        _vt_single_month_val(
            "medicaid_ltss_cost_of_care",
            "medicaid_ltss_cost_of_care_precision_residual",
            "medicaid_ltss_cost_of_care_explicit_marker",
        ),
    )
    # VT HBEE § 29.14(g)(2) (Batch 15 R8 P1 #8): actual incurred facility bills
    # replace projected facility cost when supplied for the spenddown month.
    vt_inc_fac = _vt_single_month_val(
        "medicaid_ltss_incurred_facility_care_expenses",
        "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
        "medicaid_ltss_incurred_facility_care_expenses_explicit_marker",
    )
    vt_coc = np.where(vt_inc_fac > 0.0, vt_inc_fac, vt_coc)
    vt_exp = _vt_single_month_val(
        "medicaid_ltss_medically_needy_expenses",
        "medicaid_ltss_medically_needy_expenses_precision_residual",
        "medicaid_ltss_medically_needy_expenses_explicit_marker",
    )
    ind_offset64 = vt_coc + vt_exp
    cpl_offset64 = np.asarray(person.marital_unit.sum(ind_offset64), dtype=np.float64)

    ind_special_ok = np.round(ind_gross64, 6) <= np.round(vt_sil_ind, 6)
    cpl_special_ok = np.round(cpl_gross64, 6) <= np.round(vt_sil_cpl, 6)
    ind_sd64 = np.maximum(np.maximum(ind_mn_ci64 - ind_tot_alloc, 0.0) - vt_pil, 0.0)
    cpl_sd64 = np.maximum(np.maximum(cpl_mn_ci64 - cpl_tot_alloc, 0.0) - vt_pil, 0.0)
    ind_mn_ok = np.round(ind_sd64, 6) <= np.round(ind_offset64, 6)
    cpl_mn_ok = np.round(cpl_sd64, 6) <= np.round(cpl_offset64, 6)

    # Resources for couple-vs-individual comparison (HBEE § 29.04(d)(4)):
    vt_choose_ind = np.zeros(person.count, dtype=bool)
    vt_own_res64_out = np.zeros(person.count, dtype=np.float64)
    if np.any(vt_is_cpl):
        own_res64, joint_res64 = _resolve_couple_ind_and_joint_resources64(
            person, period, branch_name=vt_bn
        )
        vt_own_res64_out = own_res64
        vt_joint_res64_out = joint_res64
        ind_res_ok = np.round(own_res64, 6) <= np.round(
            float(p_vt.resources.individual), 6
        )
        cpl_res_ok = np.round(joint_res64, 6) <= np.round(
            float(p_vt.resources.couple), 6
        )
        ind_full_ok = (ind_special_ok | ind_mn_ok) & ind_res_ok
        cpl_full_ok = (cpl_special_ok | cpl_mn_ok) & cpl_res_ok
        ind_elig_cnt = np.asarray(
            person.marital_unit.sum(ind_full_ok.astype(np.int64)), dtype=np.int64
        )
        cpl_elig_cnt = np.asarray(
            person.marital_unit.sum(cpl_full_ok.astype(np.int64)), dtype=np.int64
        )
        ind_eff_sd = np.where(ind_special_ok, 0.0, ind_sd64)
        cpl_eff_sd = np.where(cpl_special_ok, 0.0, cpl_sd64)
        ind_tot_sd = np.asarray(person.marital_unit.sum(ind_eff_sd), dtype=np.float64)
        cpl_tot_sd = np.asarray(person.marital_unit.max(cpl_eff_sd), dtype=np.float64)
        # HBEE § 29.04(d)(4): default is group of one; elect group of two ONLY
        # if it works to their advantage (more eligible spouses, or tied with
        # strictly lower total spenddown).
        use_cpl = vt_is_cpl & (
            (cpl_elig_cnt > ind_elig_cnt)
            | ((cpl_elig_cnt == ind_elig_cnt) & (cpl_tot_sd < ind_tot_sd - 1e-6))
        )
        vt_choose_ind = vt_is_cpl & (~use_cpl)

    eff_cpl = vt_is_cpl & (~vt_choose_ind)
    return {
        "vt_is_cpl": vt_is_cpl,
        "vt_choose_ind": vt_choose_ind,
        "vt_eff_cpl": eff_cpl,
        "vt_eff_gross64": np.where(eff_cpl, cpl_gross64, ind_gross64),
        "vt_eff_special_limit64": np.where(eff_cpl, vt_sil_cpl, vt_sil_ind),
        "vt_special_ok": np.where(eff_cpl, cpl_special_ok, ind_special_ok),
        "vt_mn_ok": np.where(eff_cpl, cpl_mn_ok, ind_mn_ok),
        "vt_own_res64": vt_own_res64_out,
        "vt_joint_res64": (
            vt_joint_res64_out
            if np.any(vt_is_cpl)
            else np.zeros(person.count, dtype=np.float64)
        ),
    }


def _row_explicit_input_in_sim(person, period, var_name, branch_name="default"):
    """Return a per-row boolean mask of whether each person row explicitly
    supplied ``var_name`` at ``period`` (preventing an unrelated household's
    same-month input from overriding omitted rows via sparse padding)."""
    sim = getattr(person, "simulation", None)
    if sim is None:
        return np.zeros(person.count, dtype=bool)
    h = person.get_holder(var_name)
    if h is None or period not in h.get_input_periods(branch_name=branch_name):
        return np.zeros(person.count, dtype=bool)
    rec = getattr(h, "_ltss_set_inputs", None)
    if rec and any(
        isinstance(b_p, tuple) and len(b_p) >= 2 and b_p[1] == period for b_p in rec
    ):
        return np.ones(person.count, dtype=bool)
    mk_name = f"{var_name}_explicit_marker"
    if mk_name in sim.tax_benefit_system.variables:
        mk_h = person.get_holder(mk_name)
        if mk_h is not None and period in mk_h.get_input_periods(
            branch_name=branch_name
        ):
            return np.asarray(person(mk_name, period), dtype=bool)
    sit = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_input_dict", None
    )
    if sit is None:
        anc = getattr(sim, "parent_branch", None)
        while anc is not None and sit is None:
            sit = getattr(anc, "situation_input", None) or getattr(
                anc, "_ltss_input_dict", None
            )
            anc = getattr(anc, "parent_branch", None)
    if isinstance(sit, dict) and isinstance(sit.get("people"), dict):
        pids = list(sit["people"].keys())
        if pids and (person.count % len(pids)) == 0:
            p_str = str(period)
            y_str = str(period.start.year)
            y_int = period.start.year
            flags = []
            for pid in pids:
                pdata = sit["people"].get(pid)
                vmap = pdata.get(var_name) if isinstance(pdata, dict) else None
                if isinstance(vmap, dict):
                    flags.append(
                        p_str in vmap
                        or (period.unit == "year" and (y_str in vmap or y_int in vmap))
                    )
                else:
                    flags.append(False)
            base_m = np.asarray(flags, dtype=bool)
            rep = person.count // len(pids)
            return np.tile(base_m, rep) if rep > 1 else base_m
    return np.ones(person.count, dtype=bool)


class is_medicaid_ltss_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets modeled Medicaid LTSS income threshold"
    definition_period = MONTH
    documentation = (
        "Tests only the income threshold for the selected modeled Medicaid "
        "LTSS financial pathway. Gross earned and unearned income and QIT "
        "deposits determine income after trust treatment; Washington applies "
        "the represented WAC 182-513-1340 source exclusions before its "
        "special income limit and medically needy payment thresholds. "
        "Washington medically needy expenses and cost of care are trusted "
        "inputs; this variable "
        "does not validate a trust, expense, service, or facility rate. The "
        "Washington institutional branch models the WAC 182-513-1395(4) "
        "payment threshold using income only: the excess-resources term in "
        "subsection (4)(a) is unmodeled, which makes this variable slightly "
        "lenient on its own, although the composite screen still applies "
        "the resource test. The three- or six-month spenddown process in "
        "subsection (5) and the WAC 182-515-1507 categorically needy route "
        "that bypasses the special income limit are also unmodeled. The "
        "Delaware special income limit is 250% of the SSI standard and "
        "applies only to nursing facility residents (DSSM 20100.2.2); "
        "Delaware's 100%-of-SSI standard for hospital stays is unmodeled, "
        "so the institutional setting should not be used for a hospitalized "
        "Delaware applicant. Delaware computes the $20 general exclusion "
        "from non-needs-based unearned income first, carries any unused "
        "part to earnings, deducts $65 and qualifying impairment-related "
        "work expenses, then counts half the earnings remainder (DSSM "
        "20200.2(f), 20240.1, and 20240.3). There is one general and "
        "earned exclusion per couple budget. "
        "Applicants with a community spouse receive only the eligible "
        "$20 deduction (DSSM 20990). Georgia (GA DHS Medicaid Policy "
        "Manual §§ 2407 and 2510) and Mississippi (23 Miss. Admin. Code "
        "Pt. 105, R. 6.3(A)(3) and R. 7.4) apply a strict less-than test "
        "against their 300% special income limit (countable income equal "
        "to or exceeding $2,982 in 2026 requires a QIT/Income Trust). In "
        "Mississippi, a nursing-facility or ICF/IID resident with a caller-"
        "validated Income Trust (ms_medicaid_ltss_has_valid_income_trust=True "
        "per 23 Miss. Admin. Code Pt. 103, R. 5.17(A),(C)(4)) remains "
        "income-eligible even when $0 or only partial excess income is "
        "retained in the trust; acute-care long-term hospital inpatients "
        "cannot use an Income Trust under R. 5.17(B) and Pt. 105, "
        "R. 6.3(A)(2). Wyoming applies a 300% SSI special income limit "
        "($2,982 in 2026; WY EOM Table 1A, POL M1001A/M1001D) with Miller "
        "Trusts for nursing-facility residents (POL M805 #8) but not "
        "acute hospital stays. Virginia (DMAS M1460.611, M1460.710, M00 "
        "Income Charts pp. 17-18) and Pennsylvania (55 Pa. Code §§ 181.11, "
        "181.131-.132; PA LTC Handbook 468.21-.22 & 468 Appendix A) apply "
        "300% SSI SPECIAL_INCOME without Miller Trusts and route over-cap "
        "institutional applicants to SSI-related ABD Medically Needy "
        "spenddown ($20 general to non-needs-based unearned then earned, "
        "$65 + IRWE + 1/2 earned, less medical expenses and cost of care "
        "against Virginia's Group I/II/III or Pennsylvania's $425/month "
        "medically needy income limit)."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.236",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/f-6800-qualified-income-trust",
        "https://dhss.delaware.gov/wp-content/uploads/sites/11/2026/06/2026-SSI-Related-Income-Standards-and-Medicare-Premiums.pdf#page=1",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=1",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=9",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1508",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2407/",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=26",
        "https://sites.google.com/wyo.gov/ecom/tables/table1a",
        "https://www.dmas.virginia.gov/media/6482/m14-long-term-care.pdf",
        "https://www.dmas.virginia.gov/media/6468/m00-income-charts.pdf#page=18",
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/055/chapter181/s181.11.html&d=reduce",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        setting = person("medicaid_ltss_setting", period)
        settings = setting.possible_values
        pathway = person("medicaid_ltss_financial_pathway", period)
        pathways = pathway.possible_values
        income = person("medicaid_ltss_countable_income", period)
        ci_override = person("medicaid_ltss_countable_income_override", period)
        ci_override_res = person(
            "medicaid_ltss_countable_income_override_precision_residual", period
        )
        # The special income limit is zero outside the modeled states and
        # assistance-unit sizes; the SPECIAL_INCOME pathway gate below is what
        # keeps an unmodeled person from passing with zero income.
        special_income_limit = person("medicaid_ltss_special_income_limit", period)

        # Recover exact cent values stored in float32 (within half-ULP) while
        # leaving sub-cent synthetic floats untouched so boundary comparisons
        # are not distorted by float32 storage noise.
        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        def _with_residual64(values, residual):
            val64 = np.asarray(values, dtype=np.float32).astype(np.float64)
            res64 = np.asarray(residual, dtype=np.float32).astype(np.float64)
            return np.where(res64 != 0.0, val64 + res64, _recover_cents(values))

        from policyengine_us.tools.ltss_mn_inputs import (
            eval_reformed_sparse_var_core,
            is_var_inactive,
            receives_ssi_for_period,
        )

        _cap_bn = getattr(getattr(person, "simulation", None), "branch_name", "default")
        _reformed_cap_ci = eval_reformed_sparse_var_core(
            person,
            period,
            parameters,
            "medicaid_ltss_countable_income",
            branch_name=_cap_bn,
        )
        _reformed_cap_ind = eval_reformed_sparse_var_core(
            person,
            period,
            parameters,
            "medicaid_ltss_individual_countable_income",
            branch_name=_cap_bn,
        )
        _ci_abol_cap = is_var_inactive(
            person, parameters, period, "medicaid_ltss_countable_income"
        )
        _b10_cap_st = (
            (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.KS)
        )
        _base_cap_inc = _recover_cents(income)
        if _reformed_cap_ci is not None:
            _base_cap_inc = np.where(_b10_cap_st, _reformed_cap_ci, _base_cap_inc)
        elif _reformed_cap_ind is not None:
            _base_cap_inc = np.where(_b10_cap_st, _reformed_cap_ind, _base_cap_inc)
        income_cents = np.where(
            (ci_override >= 0) & (not _ci_abol_cap),
            _with_residual64(ci_override, ci_override_res),
            _base_cap_inc,
        )
        limit_cents = _recover_cents(special_income_limit)
        ms_valid_non_hospital_income_trust = (
            (state == states.MS)
            & ~person("medicaid_ltss_is_hospital_inpatient", period)
            & person("ms_medicaid_ltss_has_valid_income_trust", period)
        )
        special_income_eligible = (
            where(
                (state == states.GA) | (state == states.MS),
                income_cents < limit_cents,
                income_cents <= limit_cents,
            )
            | ms_valid_non_hospital_income_trust
        )

        medically_needy_expenses = person(
            "medicaid_ltss_medically_needy_expenses", period
        )
        cost_of_care = person("medicaid_ltss_cost_of_care", period)
        washington_institutional_mn_eligible = (setting == settings.INSTITUTIONAL) & (
            max_(income - medically_needy_expenses, 0) <= cost_of_care
        )
        washington_hcbs_mn_eligible = (setting == settings.HCBS) & (
            max_(
                income - medically_needy_expenses - cost_of_care,
                0,
            )
            <= p.wa.medically_needy.income_level
        )
        # Virginia (DMAS M1460.611, M1460.710; M00 Income Charts p. 20) and
        # Pennsylvania (62 P.S. § 442.1; 55 Pa. Code §§ 181.11(c), 181.14,
        # 181.131-.132; PA LTC Handbook 468.22 & 468 Appendix A) SSI-related
        # ABD Medically Needy spenddown:
        # - Apply SSI disregards ($20 general to eligible unearned then earned,
        #   $65 + IRWE + 1/2 earned) to countable gross income (excluding VA
        #   Aid & Attendance and federal excluded non-income from unearned; in
        #   VA also excluding wholly state/local needs-based assistance per
        #   DMAS M1460.611 & 20 CFR 416.1124(c)(2); in PA counting state/local
        #   needs-based assistance in unearned while allowing the $20 general
        #   disregard on it per 55 Pa. Code § 181.131(b)).
        # - VA tests each monthly budget against the applicant's locality-group
        #   monthly limit (DMAS M1460.410, M1460.710).
        # - PA tests the six-month prospective spenddown period
        #   (period..period+5 months) against the six-month MNIL ($2,550).
        from policyengine_us.tools.ltss_mn_inputs import (
            compute_ltss_month_age,
            compute_medicaid_ltss_gross_earned_effective64,
            receives_ssi_for_period,
        )

        branch_name = getattr(person.simulation, "branch_name", "default")

        def _has_active_calculation(var_name, target_period):
            sim_c = getattr(person, "simulation", None)
            if sim_c is None:
                return False
            v_c = sim_c.tax_benefit_system.variables.get(var_name)
            if v_c is None:
                return False
            return (
                v_c.get_formula(target_period) is not None
                or bool(getattr(v_c, "adds", None))
                or bool(getattr(v_c, "subtracts", None))
            )

        def _abd_mn_month_balance(
            target_period,
            apply_general_disregard=True,
            in_budget_mask=None,
            budget_start_period=None,
            return_components=False,
            return_b11_details=False,
        ):
            ssi_ex = parameters(target_period).gov.ssa.ssi.income.exclusions
            st_t = person.household("state_code", target_period)
            st_vals = st_t.possible_values
            rep_e = person("medicaid_ltss_reported_gross_earned_income", target_period)
            ge_eff64, ge_is_reformed = compute_medicaid_ltss_gross_earned_effective64(
                person, target_period, parameters, branch_name=branch_name
            )
            ge_ov_on = (
                person("medicaid_ltss_gross_earned_income_override", target_period) >= 0
            ) | person(
                "medicaid_ltss_gross_earned_income_explicit_marker", target_period
            )
            rep_e_res = np.where(
                ge_ov_on,
                person(
                    "medicaid_ltss_gross_earned_income_precision_residual",
                    target_period,
                ),
                np.where(
                    (not ge_is_reformed) & (rep_e >= 0),
                    person(
                        "medicaid_ltss_reported_gross_earned_income_precision_residual",
                        target_period,
                    ),
                    0.0,
                ),
            )
            rep_e_res_raw = person(
                "medicaid_ltss_reported_gross_earned_income_precision_residual",
                target_period,
            )
            gross_e_res = person(
                "medicaid_ltss_gross_earned_income_precision_residual",
                target_period,
            )
            gross_e_ov_res = person(
                "medicaid_ltss_gross_earned_income_override_precision_residual",
                target_period,
            )
            rep_u = person(
                "medicaid_ltss_reported_gross_unearned_income", target_period
            )
            rep_u_res_raw = person(
                "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                target_period,
            )
            gross_u_res = person(
                "medicaid_ltss_gross_unearned_income_precision_residual",
                target_period,
            )
            gross_u_ov_res = person(
                "medicaid_ltss_gross_unearned_income_override_precision_residual",
                target_period,
            )
            qit_e = person("medicaid_ltss_qit_adjusted_earned_income", target_period)
            qit_u = person("medicaid_ltss_qit_adjusted_unearned_income", target_period)
            # In VA, PA, MI, WI, RI, LA, WV, and MD (no QIT), preserve float64
            # precision from reported, directly supplied, or reformed gross
            # inputs above $131,072 and tie each residual to the exact source &
            # month actually used.
            mn_no_qit_state = (
                (st_t == st_vals.VA)
                | (st_t == st_vals.PA)
                | (st_t == st_vals.MI)
                | (st_t == st_vals.WI)
                | (st_t == st_vals.RI)
                | (st_t == st_vals.LA)
                | (st_t == st_vals.WV)
                | (st_t == st_vals.MD)
                | (st_t == st_vals.NC)
                | (st_t == st_vals.KS)
                | (st_t == st_vals.NE)
                | (st_t == st_vals.UT)
                | (st_t == st_vals.MT)
                | (st_t == st_vals.ND)
                | (st_t == st_vals.MA)
                | (st_t == st_vals.MN)
                | (st_t == st_vals.MO)
                | (st_t == st_vals.CT)
                | (st_t == st_vals.IL)
                | (st_t == st_vals.ME)
                | (st_t == st_vals.NH)
                | (st_t == st_vals.VT)
                | (st_t == st_vals.HI)
                | (st_t == st_vals.CA)
                | (st_t == st_vals.NY)
                | (st_t == st_vals.DC)
            )
            gross_e_h = (
                person.get_holder("medicaid_ltss_gross_earned_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            gross_u_h = (
                person.get_holder("medicaid_ltss_gross_unearned_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            gross_e_direct = gross_e_h is not None and target_period in (
                set(gross_e_h.get_input_periods(branch_name=branch_name))
                & set(gross_e_h.get_known_periods(branch_name=branch_name))
            )
            gross_u_direct = gross_u_h is not None and target_period in (
                set(gross_u_h.get_input_periods(branch_name=branch_name))
                & set(gross_u_h.get_known_periods(branch_name=branch_name))
            )
            gross_e_ov = person(
                "medicaid_ltss_gross_earned_income_override", target_period
            )
            gross_u_ov = person(
                "medicaid_ltss_gross_unearned_income_override", target_period
            )
            has_gross_e_ov = gross_e_ov >= 0
            has_gross_u_ov = gross_u_ov >= 0

            def _is_income_var_reformed(var_name):
                sim_i = getattr(person, "simulation", None)
                if sim_i is None:
                    return False
                from policyengine_us.tools.ltss_mn_inputs import (
                    _is_reformed_in_tbs,
                    is_var_abolished,
                )

                return _is_reformed_in_tbs(
                    sim_i.tax_benefit_system, var_name, target_period
                )

            gross_e_reformed = _is_income_var_reformed(
                "medicaid_ltss_gross_earned_income"
            )
            gross_u_reformed = _is_income_var_reformed(
                "medicaid_ltss_gross_unearned_income"
            )
            qit_e_reformed = _is_income_var_reformed(
                "medicaid_ltss_qit_adjusted_earned_income"
            )
            qit_u_reformed = _is_income_var_reformed(
                "medicaid_ltss_qit_adjusted_unearned_income"
            )
            qit_e_f32 = np.asarray(qit_e, dtype=np.float32)
            qit_u_f32 = np.asarray(qit_u, dtype=np.float32)
            qit_e_max_ulp = (
                float(np.spacing(np.max(np.abs(qit_e_f32)))) if qit_e_f32.size else 0.0
            )
            qit_u_max_ulp = (
                float(np.spacing(np.max(np.abs(qit_u_f32)))) if qit_u_f32.size else 0.0
            )
            qit_e_ulp_lim = np.maximum(
                np.maximum(
                    512.0 * np.spacing(np.abs(qit_e_f32)).astype(np.float64),
                    8.0 * qit_e_max_ulp,
                ),
                0.05,
            )
            qit_u_ulp_lim = np.maximum(
                np.maximum(
                    512.0 * np.spacing(np.abs(qit_u_f32)).astype(np.float64),
                    8.0 * qit_u_max_ulp,
                ),
                0.05,
            )
            qit_e_h = (
                person.get_holder("medicaid_ltss_qit_adjusted_earned_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            qit_u_h = (
                person.get_holder("medicaid_ltss_qit_adjusted_unearned_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            qit_e_direct = qit_e_h is not None and target_period in (
                set(qit_e_h.get_input_periods(branch_name=branch_name))
                & set(qit_e_h.get_known_periods(branch_name=branch_name))
            )
            qit_u_direct = qit_u_h is not None and target_period in (
                set(qit_u_h.get_input_periods(branch_name=branch_name))
                & set(qit_u_h.get_known_periods(branch_name=branch_name))
            )
            qit_e_direct_res = person(
                "medicaid_ltss_qit_adjusted_earned_income_precision_residual",
                target_period,
            )
            qit_u_direct_res = person(
                "medicaid_ltss_qit_adjusted_unearned_income_precision_residual",
                target_period,
            )
            qit_e_direct_res_valid = (
                qit_e_direct
                & (qit_e_direct_res != 0)
                & (
                    np.abs(np.asarray(qit_e_direct_res, dtype=np.float64))
                    <= qit_e_ulp_lim
                )
            )
            qit_u_direct_res_valid = (
                qit_u_direct
                & (qit_u_direct_res != 0)
                & (
                    np.abs(np.asarray(qit_u_direct_res, dtype=np.float64))
                    <= qit_u_ulp_lim
                )
            )
            gross_e_src_direct = has_gross_e_ov | gross_e_direct
            gross_u_src_direct = has_gross_u_ov | gross_u_direct
            active_gross_e_res = np.where(gross_e_direct, gross_e_res, gross_e_ov_res)
            active_gross_u_res = np.where(gross_u_direct, gross_u_res, gross_u_ov_res)
            gross_e_res_valid = (
                gross_e_src_direct
                & (not qit_e_direct)
                & (not qit_e_reformed)
                & (active_gross_e_res != 0)
                & (
                    np.abs(np.asarray(active_gross_e_res, dtype=np.float64))
                    <= qit_e_ulp_lim
                )
                & (
                    gross_e_direct
                    | ~has_gross_e_ov
                    | (
                        qit_e_f32
                        == np.maximum(
                            np.asarray(gross_e_ov, dtype=np.float32), np.float32(0.0)
                        )
                    )
                )
            )
            gross_u_res_valid = (
                gross_u_src_direct
                & (not qit_u_direct)
                & (not qit_u_reformed)
                & (active_gross_u_res != 0)
                & (
                    np.abs(np.asarray(active_gross_u_res, dtype=np.float64))
                    <= qit_u_ulp_lim
                )
                & (
                    gross_u_direct
                    | ~has_gross_u_ov
                    | (
                        qit_u_f32
                        == np.maximum(
                            np.asarray(gross_u_ov, dtype=np.float32), np.float32(0.0)
                        )
                    )
                )
            )
            rep_e_res_valid = (
                (~gross_e_src_direct)
                & (not qit_e_direct)
                & (not gross_e_reformed)
                & (not qit_e_reformed)
                & (rep_e > 0)
                & (qit_e_f32 == np.asarray(rep_e, dtype=np.float32))
                & (rep_e_res_raw != 0)
                & (np.abs(np.asarray(rep_e_res_raw, dtype=np.float64)) <= qit_e_ulp_lim)
            )
            rep_u_res_valid = (
                (~gross_u_src_direct)
                & (not qit_u_direct)
                & (not gross_u_reformed)
                & (not qit_u_reformed)
                & (rep_u > 0)
                & (qit_u_f32 == np.asarray(rep_u, dtype=np.float32))
                & (rep_u_res_raw != 0)
                & (np.abs(np.asarray(rep_u_res_raw, dtype=np.float64)) <= qit_u_ulp_lim)
            )
            eff_e_res = np.where(
                qit_e_direct_res_valid,
                qit_e_direct_res,
                np.where(
                    gross_e_res_valid,
                    active_gross_e_res,
                    np.where(rep_e_res_valid, rep_e_res_raw, 0.0),
                ),
            )
            eff_u_res = np.where(
                qit_u_direct_res_valid,
                qit_u_direct_res,
                np.where(
                    gross_u_res_valid,
                    active_gross_u_res,
                    np.where(rep_u_res_valid, rep_u_res_raw, 0.0),
                ),
            )
            mn_earned = np.where(
                mn_no_qit_state
                & ge_is_reformed
                & (not qit_e_direct)
                & (not qit_e_reformed),
                np.maximum(ge_eff64, 0.0),
                np.where(
                    mn_no_qit_state & (eff_e_res != 0),
                    np.maximum(_with_residual64(qit_e, eff_e_res), 0.0),
                    _recover_cents(max_(qit_e, 0)),
                ),
            )
            mn_unearned_gross = np.where(
                mn_no_qit_state & (eff_u_res != 0),
                np.maximum(_with_residual64(qit_u, eff_u_res), 0.0),
                _recover_cents(max_(qit_u, 0)),
            )
            mn_va_aa = _recover_cents(
                max_(
                    person("medicaid_ltss_va_aid_and_attendance_income", target_period),
                    0,
                )
            )
            mn_fed_non_inc_raw = max_(
                person("medicaid_ltss_excluded_non_income", target_period), 0
            )
            mn_fed_non_inc_res = person(
                "medicaid_ltss_excluded_non_income_precision_residual", target_period
            )
            mn_fed_non_inc = np.where(
                mn_fed_non_inc_res != 0,
                np.maximum(
                    _with_residual64(mn_fed_non_inc_raw, mn_fed_non_inc_res), 0.0
                ),
                _recover_cents(mn_fed_non_inc_raw),
            )
            mn_ri_ltci = np.where(
                st_t == st_vals.RI,
                _recover_cents(
                    max_(
                        person(
                            "ri_medicaid_ltss_qualifying_ltci_distributions",
                            target_period,
                        ),
                        0,
                    )
                ),
                0.0,
            )
            mn_ri_va_reduced = np.where(
                st_t == st_vals.RI,
                _recover_cents(
                    max_(
                        person("ri_medicaid_ltss_reduced_va_pension", target_period),
                        0,
                    )
                ),
                0.0,
            )
            # 20 CFR § 416.1124(c)(6) & (22) and § 416.1112(c)(2) (incorporated
            # into federal SSI methodology for MI Approved State Plan MI-25-0101,
            # WI Approved State Plan WI-25-0005 p. 88, and RI 210-RICR-50-00-2
            # § 2.5(B)(1) & 210-RICR-40-00-3): exclude countable-resource
            # interest/dividends and infrequent/irregular unearned (<= $60/qtr)
            # & earned (<= $30/qtr) income in MI, WI, and RI SSI-method
            # medically needy budgeting (with SSA POMS SI 00810.410 H.1 overlap
            # guards preventing double-exclusion of other excluded unearned
            # income even when explicit interest/dividend overlap is $0).
            mn_b9_int_div = np.zeros_like(mn_unearned_gross, dtype=np.float64)
            mn_b9_infreq_u = np.zeros_like(mn_unearned_gross, dtype=np.float64)
            mn_b9_infreq_e = np.zeros_like(mn_earned, dtype=np.float64)
            b9_ssi_excl_mask = (
                (st_t == st_vals.MI) | (st_t == st_vals.WI) | (st_t == st_vals.RI)
            )
            # Approved SPA KS-25-0019 p. 46, NC MA-2250 IX.B, 477 NAC ch. 22
            # § 005, Utah R414-304-11(1), Montana ARM 37.82.1313, and North
            # Dakota N.D. Admin. Code § 75-02-02.1-38.1(1)(h) (42 U.S.C.
            # § 1382a(b)(23)): exclude countable-resource / liquid-asset
            # interest and dividend income.
            ssi_int_div_excl_mask = (
                b9_ssi_excl_mask
                | (st_t == st_vals.NC)
                | (st_t == st_vals.KS)
                | (st_t == st_vals.NE)
                | (st_t == st_vals.UT)
                | (st_t == st_vals.MT)
                | (st_t == st_vals.ND)
                | (st_t == st_vals.DC)
            )
            # SSA § 1612(b)(3), SPA LA-23-0002 p. 56, WV IMM § 24.7.2.D,
            # NC MA-2250 IX.B, KDHE § 7241, 477 NAC ch. 22 § 005, Utah
            # R414-304-11(1), & Montana ARM 37.82.1313: apply the federal
            # $60/$30 quarterly infrequent/irregular exclusions.
            ssi_infreq_excl_mask = (
                b9_ssi_excl_mask
                | (st_t == st_vals.LA)
                | (st_t == st_vals.WV)
                | (st_t == st_vals.NC)
                | (st_t == st_vals.KS)
                | (st_t == st_vals.NE)
                | (st_t == st_vals.UT)
                | (st_t == st_vals.MT)
                | (st_t == st_vals.NH)
                | (st_t == st_vals.DC)
            )
            if np.any(ssi_infreq_excl_mask | ssi_int_div_excl_mask):

                def _mn_b9_int_div_at(mp):
                    raw_id = _recover_cents(
                        max_(person("medicaid_ltss_interest_income", mp), 0)
                    ) + _recover_cents(
                        max_(person("medicaid_ltss_dividend_income", mp), 0)
                    )
                    countable_id = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_countable_interest_and_dividend_income",
                                mp,
                            ),
                            0,
                        )
                    )
                    return np.maximum(raw_id - countable_id, 0.0)

                def _mn_b9_non_int_other_u_excl_at(mp):
                    # SSA POMS SI 00810.410 H.1: exclude unearned income
                    # already excluded under another exclusion (VA A&A, federal
                    # non-income, state/local needs-based aid, MI FIP/RCA, RI
                    # qualifying LTCI) before applying the $60/quarter
                    # infrequent/irregular exclusion.
                    return (
                        _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_va_aid_and_attendance_income", mp
                                ),
                                0,
                            )
                        )
                        + _recover_cents(
                            max_(person("medicaid_ltss_excluded_non_income", mp), 0)
                        )
                        + np.where(
                            st_t == st_vals.RI,
                            _recover_cents(
                                max_(
                                    person(
                                        "ri_medicaid_ltss_qualifying_ltci_distributions",
                                        mp,
                                    ),
                                    0,
                                )
                            )
                            + _recover_cents(
                                max_(
                                    person("ri_medicaid_ltss_reduced_va_pension", mp),
                                    0,
                                )
                            ),
                            0.0,
                        )
                        + np.where(
                            st_t == st_vals.MI,
                            _recover_cents(
                                max_(
                                    person("mi_medicaid_ltss_excluded_fip_and_rca", mp),
                                    0,
                                )
                            ),
                            0.0,
                        )
                        + _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_state_local_needs_based_assistance",
                                    mp,
                                ),
                                0,
                            )
                        )
                    )

                def _mn_b9_net_infreq_u_at(mp, int_div_val, non_int_other_excl_val):
                    raw_iu = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_infrequent_or_irregular_unearned_income",
                                mp,
                            ),
                            0,
                        )
                    )
                    raw_ovl = _recover_cents(
                        person(
                            "medicaid_ltss_infrequent_unearned_overlapping_interest_and_dividends",
                            mp,
                        )
                    )
                    int_ovl = np.where(
                        raw_ovl >= 0.0,
                        np.minimum(raw_ovl, int_div_val),
                        int_div_val,
                    )
                    raw_other_ovl = _recover_cents(
                        person(
                            "medicaid_ltss_infrequent_unearned_overlapping_other_exclusions",
                            mp,
                        )
                    )
                    other_ovl = np.where(
                        raw_other_ovl >= 0.0,
                        np.minimum(raw_other_ovl, non_int_other_excl_val),
                        non_int_other_excl_val,
                    )
                    eff_ovl = np.minimum(raw_iu, int_ovl + other_ovl)
                    return np.maximum(raw_iu - eff_ovl, 0.0)

                b9_cur_int_div = _mn_b9_int_div_at(target_period)
                b9_cur_non_int_other_u_excl = _mn_b9_non_int_other_u_excl_at(
                    target_period
                )
                # 42 U.S.C. § 1382a(b)(23), 20 C.F.R. § 416.1124(c)(22), LA-23-0028 p. 40,
                # WV-25-0003 p. 94, KS-25-0019 p. 46, NC MA-2250, NE SPA NE-19-0005:
                # exclude countable-resource interest & dividends in SSI-method
                # medically needy budgets.
                int_div_excl_mask = (
                    ssi_int_div_excl_mask | (st_t == st_vals.LA) | (st_t == st_vals.WV)
                )
                mn_b9_int_div = np.where(int_div_excl_mask, b9_cur_int_div, 0.0)
                infreq_u_cap = float(
                    ssi_ex.infrequent_or_irregular.unearned_quarterly_cap
                )
                infreq_e_cap = float(
                    ssi_ex.infrequent_or_irregular.earned_quarterly_cap
                )
                q_start_m = ((target_period.start.month - 1) // 3) * 3 + 1
                q_u_used = np.zeros_like(mn_unearned_gross, dtype=np.float64)
                q_e_used = np.zeros_like(mn_earned, dtype=np.float64)
                cq_u_used = np.zeros_like(mn_unearned_gross, dtype=np.float64)
                cq_e_used = np.zeros_like(mn_earned, dtype=np.float64)
                for qm in range(q_start_m, target_period.start.month):
                    qp = target_period.offset(qm - target_period.start.month, "month")
                    qp_ex = parameters(qp).gov.ssa.ssi.income.exclusions
                    qp_u_cap = float(
                        qp_ex.infrequent_or_irregular.unearned_quarterly_cap
                    )
                    qp_e_cap = float(qp_ex.infrequent_or_irregular.earned_quarterly_cap)
                    q_u_cand_m = _mn_b9_net_infreq_u_at(
                        qp,
                        _mn_b9_int_div_at(qp),
                        _mn_b9_non_int_other_u_excl_at(qp),
                    )
                    q_u_excl_m = np.minimum(
                        q_u_cand_m,
                        np.maximum(qp_u_cap - q_u_used, 0.0),
                    )
                    q_e_cand_m = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_infrequent_or_irregular_earned_income",
                                qp,
                            ),
                            0,
                        )
                    )
                    q_e_excl_m = np.minimum(
                        q_e_cand_m,
                        np.maximum(qp_e_cap - q_e_used, 0.0),
                    )
                    q_u_used = q_u_used + q_u_excl_m
                    q_e_used = q_e_used + q_e_excl_m
                    if return_components:
                        cq_u_cand_m = np.asarray(
                            person.marital_unit.sum(
                                np.where(ssi_infreq_excl_mask, q_u_cand_m, 0.0)
                            ),
                            dtype=np.float64,
                        )
                        cq_e_cand_m = np.asarray(
                            person.marital_unit.sum(
                                np.where(ssi_infreq_excl_mask, q_e_cand_m, 0.0)
                            ),
                            dtype=np.float64,
                        )
                        cq_u_used = cq_u_used + np.minimum(
                            cq_u_cand_m, np.maximum(qp_u_cap - cq_u_used, 0.0)
                        )
                        cq_e_used = cq_e_used + np.minimum(
                            cq_e_cand_m, np.maximum(qp_e_cap - cq_e_used, 0.0)
                        )
                # 42 U.S.C. § 1382a(b)(3) & SSA POMS SI 00810.410 exclude the
                # first $60/$30 per quarter in LA/WV/MI/WI/RI (LA-aligned rule).
                cur_infreq_u_cand = np.where(
                    ssi_infreq_excl_mask,
                    _mn_b9_net_infreq_u_at(
                        target_period,
                        np.where(int_div_excl_mask, b9_cur_int_div, 0.0),
                        b9_cur_non_int_other_u_excl,
                    ),
                    0.0,
                )
                cur_infreq_e_cand = np.where(
                    ssi_infreq_excl_mask,
                    _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_infrequent_or_irregular_earned_income",
                                target_period,
                            ),
                            0,
                        )
                    ),
                    0.0,
                )
                mn_b9_infreq_u = np.minimum(
                    cur_infreq_u_cand,
                    np.maximum(infreq_u_cap - q_u_used, 0.0),
                )
                mn_b9_infreq_e = np.minimum(
                    cur_infreq_e_cand,
                    np.maximum(infreq_e_cap - q_e_used, 0.0),
                )
                if return_components:
                    couple_b9_infreq_u = np.minimum(
                        np.asarray(
                            person.marital_unit.sum(cur_infreq_u_cand),
                            dtype=np.float64,
                        ),
                        np.maximum(infreq_u_cap - cq_u_used, 0.0),
                    )
                    couple_b9_infreq_e = np.minimum(
                        np.asarray(
                            person.marital_unit.sum(cur_infreq_e_cand),
                            dtype=np.float64,
                        ),
                        np.maximum(infreq_e_cap - cq_e_used, 0.0),
                    )
                else:
                    couple_b9_infreq_u = np.zeros_like(
                        mn_unearned_gross, dtype=np.float64
                    )
                    couple_b9_infreq_e = np.zeros_like(mn_earned, dtype=np.float64)
            else:
                cur_infreq_e_cand = np.zeros_like(mn_earned, dtype=np.float64)
                couple_b9_infreq_u = np.zeros_like(mn_unearned_gross, dtype=np.float64)
                couple_b9_infreq_e = np.zeros_like(mn_earned, dtype=np.float64)
            # Approved WI State Plan SPA WI-25-0005 p. 90 & WI MEH § 15.3.35:
            # temporary Social Security COLA disregard in Wisconsin SSI-related
            # medically needy spenddown budgeting from January until new FPL
            # amounts take effect (February 1 for new applications; March 1 for
            # ongoing cases via explicit wi_medicaid_ltss_social_security_cola_disregard).
            mn_wi_ss_cola = np.zeros_like(mn_unearned_gross, dtype=np.float64)
            if np.any(st_t == st_vals.WI):
                wi_cola_raw = _recover_cents(
                    person(
                        "wi_medicaid_ltss_social_security_cola_disregard", target_period
                    )
                )
                wi_cola_auto = np.zeros_like(mn_unearned_gross, dtype=np.float64)
                if target_period.start.month in (1, 2, 3):
                    from policyengine_core import periods as pe_periods

                    prev_dec = pe_periods.period(f"{target_period.start.year - 1}-12")
                    cur_wi_mnil = float(
                        parameters(
                            target_period
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.wi.medically_needy.income_level
                    )
                    prev_wi_mnil = float(
                        parameters(
                            prev_dec
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.wi.medically_needy.income_level
                    )
                    if cur_wi_mnil <= prev_wi_mnil:
                        ss_cur_yr = np.maximum(
                            np.asarray(
                                person("social_security", target_period.this_year),
                                dtype=np.float64,
                            ),
                            0.0,
                        )
                        if np.any(ss_cur_yr > 0.0):
                            ss_cur_mo = ss_cur_yr / MONTHS_IN_YEAR
                            prev_yr = prev_dec.this_year
                            sim_c = getattr(person, "simulation", None)
                            has_prev_ss = False
                            if sim_c is not None:
                                for _ss_v in (
                                    "social_security",
                                    "social_security_retirement",
                                    "social_security_disability",
                                    "social_security_dependents",
                                    "social_security_survivors",
                                ):
                                    if _ss_v in sim_c.tax_benefit_system.variables:
                                        _ss_h = person.get_holder(_ss_v)
                                        if prev_yr in set(
                                            _ss_h.get_input_periods(
                                                branch_name=branch_name
                                            )
                                        ):
                                            has_prev_ss = True
                                            break
                            ss_prev_mk_h = (
                                person.get_holder(
                                    "medicaid_ltss_social_security_explicit_marker"
                                )
                                if sim_c is not None
                                and "medicaid_ltss_social_security_explicit_marker"
                                in sim_c.tax_benefit_system.variables
                                else None
                            )
                            has_prev_ss_mk = ss_prev_mk_h is not None and (
                                prev_yr
                                in set(
                                    ss_prev_mk_h.get_input_periods(
                                        branch_name=branch_name
                                    )
                                )
                            )
                            cola_r = float(
                                parameters(prev_dec).gov.ssa.cola_history.rate
                            )
                            wi_cola_rate_est = (
                                ss_cur_mo * cola_r / (1.0 + cola_r)
                                if cola_r > 0.0
                                else np.zeros_like(ss_cur_mo, dtype=np.float64)
                            )
                            # Under SSA's dime-and-dollar truncation rules,
                            # B_jan <= P_dec * (1 + r) implies B_dec = floor(P_dec)
                            # >= floor(B_jan / (1 + r)), so B_jan - floor(B_jan / (1 + r))
                            # is the tight statutory upper bound on any valid SSA
                            # COLA increase while still capping overstated part-year
                            # prior-year differences (WI MEH § 15.3.35).
                            wi_cola_max = (
                                np.maximum(
                                    ss_cur_mo
                                    - np.floor(ss_cur_mo / (1.0 + cola_r) + 1e-9),
                                    wi_cola_rate_est,
                                )
                                if cola_r > 0.0
                                else np.zeros_like(ss_cur_mo, dtype=np.float64)
                            )
                            if has_prev_ss or has_prev_ss_mk:
                                ss_prev_mo = (
                                    np.maximum(
                                        np.asarray(
                                            person("social_security", prev_yr),
                                            dtype=np.float64,
                                        ),
                                        0.0,
                                    )
                                    / MONTHS_IN_YEAR
                                )
                                ss_prev_cola_cap = np.minimum(
                                    np.maximum(ss_cur_mo - ss_prev_mo, 0.0),
                                    wi_cola_max,
                                )
                                if has_prev_ss_mk:
                                    ss_prev_explicit = np.asarray(
                                        person(
                                            "medicaid_ltss_social_security_explicit_marker",
                                            prev_yr,
                                        ),
                                        dtype=bool,
                                    )
                                    wi_cola_auto = np.where(
                                        ss_prev_explicit,
                                        np.where(
                                            ss_prev_mo > 0.0,
                                            ss_prev_cola_cap,
                                            0.0,
                                        ),
                                        wi_cola_rate_est,
                                    )
                                else:
                                    wi_cola_auto = np.where(
                                        ss_prev_mo > 0.0,
                                        ss_prev_cola_cap,
                                        wi_cola_rate_est,
                                    )
                            else:
                                wi_cola_auto = wi_cola_rate_est
                mn_wi_ss_cola = np.where(
                    st_t == st_vals.WI,
                    np.where(wi_cola_raw >= 0.0, wi_cola_raw, wi_cola_auto),
                    0.0,
                )
            # Minn. Stat. § 256B.056 subd. 4(f): Minnesota counts VA Aid &
            # Attendance and unusual medical expense payments as income.
            # California DHCS Medi-Cal Manual Art. 10J p. 6 (38 U.S.C.
            # § 5503(d)): for a permanently institutionalized veteran without a
            # spouse or minor child, VA Aid & Attendance exclusion is capped at
            # $90/month (ca.medically_needy.va_aid_and_attendance_exclusion_cap)
            # and excess counts toward Share of Cost.
            ca_va_aa_cap = float(
                parameters(
                    target_period
                ).gov.hhs.medicaid.eligibility.long_term_care.financial.ca.medically_needy.va_aid_and_attendance_exclusion_cap
            )
            ca_base_pna_t = float(
                parameters(
                    target_period
                ).gov.hhs.medicaid.eligibility.long_term_care.financial.ca.medically_needy.personal_needs_allowance
            )
            ca_mn_ov_t = _recover_cents(
                person("ca_medicaid_ltss_maintenance_need_allowance", target_period)
            )
            # DHCS Article 10J (c310.pdf p. 5): the $90 single-veteran VA Aid &
            # Attendance cap applies only on continuing/permanent LTC stays —
            # NOT when a spouse/dependent is present or during the month of
            # admission (ca_medicaid_ltss_is_admission_month, including first-day
            # admission with a $35 PNA). Continuing stays with home-upkeep
            # allowances remain subject to the $90 cap.
            ca_is_adm_mo_t = np.asarray(
                person("ca_medicaid_ltss_is_admission_month", target_period),
                dtype=bool,
            )
            ca_is_temp_no_full_mo_t = np.asarray(
                person(
                    "ca_medicaid_ltss_is_temporary_stay_without_full_calendar_month",
                    target_period,
                ),
                dtype=bool,
            )
            ca_has_spouse_or_dep = (
                np.asarray(
                    person("medicaid_ltss_has_community_spouse", target_period),
                    dtype=bool,
                )
                | (person.marital_unit.nb_persons() >= 2)
                | (
                    _recover_cents(
                        max_(
                            person("ca_medicaid_ltss_family_allowance", target_period),
                            0,
                        )
                    )
                    > 0.0
                )
                | ca_is_adm_mo_t
                | ca_is_temp_no_full_mo_t
            )
            mn_va_aa_eff = np.where(
                st_t == st_vals.MN,
                0.0,
                np.where(
                    (st_t == st_vals.CA) & (~ca_has_spouse_or_dep),
                    np.minimum(mn_va_aa, ca_va_aa_cap),
                    mn_va_aa,
                ),
            )
            mn_unearned_base = np.maximum(
                mn_unearned_gross
                - mn_va_aa_eff
                - mn_fed_non_inc
                - mn_ri_ltci
                - mn_ri_va_reduced
                - mn_b9_int_div
                - mn_b9_infreq_u
                - mn_wi_ss_cola,
                0.0,
            )
            mn_earned_ssi = np.maximum(mn_earned - mn_b9_infreq_e, 0.0)
            nb_aid_explicit = person(
                "medicaid_ltss_state_local_needs_based_assistance_explicit_marker",
                target_period,
            )
            nb_aid_has_calc = _has_active_calculation(
                "medicaid_ltss_state_local_needs_based_assistance", target_period
            )
            nb_aid_single_month_state = (
                (st_t == st_vals.LA)
                | (st_t == st_vals.WV)
                | (st_t == st_vals.MD)
                | (st_t == st_vals.NC)
                | (st_t == st_vals.KS)
                | (st_t == st_vals.NE)
                | (st_t == st_vals.UT)
                | (st_t == st_vals.MT)
                | (st_t == st_vals.ND)
                | (st_t == st_vals.MA)
                | (st_t == st_vals.MN)
                | (st_t == st_vals.MO)
                | (st_t == st_vals.CT)
                | (st_t == st_vals.IL)
                | (st_t == st_vals.ME)
                | (st_t == st_vals.DC)
            )
            mn_state_local_nb_raw = max_(
                person(
                    "medicaid_ltss_state_local_needs_based_assistance",
                    target_period,
                ),
                0,
            )
            mn_state_local_nb_res = person(
                "medicaid_ltss_state_local_needs_based_assistance_precision_residual",
                target_period,
            )
            mn_state_local_nb_val = np.where(
                mn_state_local_nb_res != 0,
                np.maximum(
                    _with_residual64(mn_state_local_nb_raw, mn_state_local_nb_res), 0.0
                ),
                _recover_cents(mn_state_local_nb_raw),
            )
            mn_state_local_nb = np.minimum(
                np.where(
                    nb_aid_single_month_state
                    & ~nb_aid_explicit
                    & (not nb_aid_has_calc),
                    0.0,
                    mn_state_local_nb_val,
                ),
                mn_unearned_base,
            )
            # VA (DMAS M1460.611; 20 CFR 416.1124(c)(2)), MI (BEM 503 p. 17:
            # wholly state/local SDA plus federally funded FIP & RCA via
            # mi_medicaid_ltss_excluded_fip_and_rca), WI (MEH 15.3.37), RI
            # (210-RICR-40-00-3 § 3.4.4), LA, WV, and MD exclude qualifying
            # needs-based assistance from countable unearned income; PA counts
            # wholly state/local aid in unearned income but allows the $20
            # general disregard against it (55 Pa. Code § 181.131(b)).
            excl_state_local_nb = (
                (st_t == st_vals.VA)
                | (st_t == st_vals.MI)
                | (st_t == st_vals.WI)
                | (st_t == st_vals.RI)
                | (st_t == st_vals.LA)
                | (st_t == st_vals.WV)
                | (st_t == st_vals.MD)
                | (st_t == st_vals.NC)
                | (st_t == st_vals.KS)
                | (st_t == st_vals.NE)
                | (st_t == st_vals.UT)
                | (st_t == st_vals.MT)
                | (st_t == st_vals.ND)
                | (st_t == st_vals.MA)
                | (st_t == st_vals.MN)
                | (st_t == st_vals.MO)
                | (st_t == st_vals.CT)
                | (st_t == st_vals.IL)
                | (st_t == st_vals.ME)
                | (st_t == st_vals.DC)
            )
            mn_unearned_after_sl = np.where(
                excl_state_local_nb,
                np.maximum(mn_unearned_base - mn_state_local_nb, 0.0),
                mn_unearned_base,
            )
            mn_mi_fip_rca = np.where(
                st_t == st_vals.MI,
                np.minimum(
                    _recover_cents(
                        max_(
                            person(
                                "mi_medicaid_ltss_excluded_fip_and_rca", target_period
                            ),
                            0,
                        )
                    ),
                    mn_unearned_after_sl,
                ),
                0.0,
            )
            mn_unearned = np.maximum(mn_unearned_after_sl - mn_mi_fip_rca, 0.0)
            mn_needs_based_raw = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_qit_adjusted_needs_based_income", target_period
                    ),
                    0,
                )
            )
            mn_needs_based_bar = np.where(
                excl_state_local_nb | (st_t == st_vals.PA),
                np.maximum(mn_needs_based_raw - mn_state_local_nb - mn_mi_fip_rca, 0.0),
                mn_needs_based_raw,
            )
            general_excl = float(ssi_ex.general) if apply_general_disregard else 0.0
            mn_unearned_disregard = np.minimum(
                np.maximum(mn_unearned - mn_needs_based_bar, 0.0),
                general_excl,
            )
            mn_unused_general = np.maximum(general_excl - mn_unearned_disregard, 0.0)
            # 20 CFR § 416.1112(c)(3), Approved MI State Plan MI-25-0101
            # p. 96, Approved WI State Plan WI-25-0005 p. 88, RI 210-RICR-40-00-3
            # § 3.4.3(A)(6) & SPA NE-19-0005 p. 56 (20 CFR § 416.1112(c)(3)):
            # apply the SSI student earned-income exclusion consecutively from
            # January up to the annual cap before $20, $65/$85, IRWE, halving,
            # and BWE.
            mn_student_excl = np.zeros_like(mn_earned_ssi, dtype=np.float64)
            couple_student_excl = np.zeros_like(mn_earned_ssi, dtype=np.float64)
            stu_state_mask = (
                (st_t == st_vals.MI)
                | (st_t == st_vals.WI)
                | (st_t == st_vals.RI)
                | (st_t == st_vals.NC)
                | (st_t == st_vals.NE)
            )
            cur_month_age = None
            if np.any(stu_state_mask):
                cur_month_age, _ = compute_ltss_month_age(
                    person, target_period, branch_name=branch_name
                )
                stu_p = ssi_ex.blind_or_disabled_working_student
                tp_yr = target_period.this_year
                reg_cur = np.asarray(
                    person(
                        "medicaid_ltss_is_ssi_regularly_attending_student",
                        target_period,
                    ),
                    dtype=bool,
                )
                reg_exp_cur = np.asarray(
                    person(
                        "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker",
                        target_period,
                    ),
                    dtype=bool,
                )
                ft_cur = np.asarray(person("is_full_time_student", tp_yr), dtype=bool)
                cur_stu_attending = np.where(reg_exp_cur, reg_cur, reg_cur | ft_cur)
                try:
                    abd_yr_stu = np.asarray(
                        person("is_ssi_aged_blind_disabled", tp_yr), dtype=bool
                    )
                except AttributeError:
                    abd_yr_stu = np.zeros(person.count, dtype=bool)
                stu_ssdi_dis = (
                    (st_t == st_vals.RI)
                    | (st_t == st_vals.MI)
                    | (st_t == st_vals.WI)
                    | (st_t == st_vals.NC)
                    | (st_t == st_vals.KS)
                    | (st_t == st_vals.NE)
                ) & (person("social_security_disability", tp_yr) > 0)
                stu_bd = (
                    person("is_blind", tp_yr)
                    | person("meets_ssi_disability_criteria", tp_yr)
                    | stu_ssdi_dis
                    | ((cur_month_age < 65) & abd_yr_stu)
                )
                # Under 20 CFR §§ 416.1112(c)(3), 416.1161(a)(1) & SSA POMS
                # SI 00820.510, in a WI ABD couple budget a non-ABD spouse
                # under age 22 regularly attending school also receives the
                # shared couple student earned-income exclusion.
                if return_components:
                    wi_mu_has_abd = (st_t == st_vals.WI) & np.asarray(
                        person.marital_unit.any(stu_bd | abd_yr_stu), dtype=bool
                    )
                    stu_bd_couple = stu_bd | wi_mu_has_abd
                else:
                    stu_bd_couple = stu_bd
                stu_age_abd = (cur_month_age < stu_p.age_limit) & stu_bd
                is_mn_student = stu_state_mask & cur_stu_attending & stu_age_abd
                is_couple_student = (
                    stu_state_mask
                    & cur_stu_attending
                    & (cur_month_age < stu_p.age_limit)
                    & stu_bd_couple
                )
                if np.any(is_mn_student) or np.any(is_couple_student):
                    stu_mo = float(stu_p.amount)
                    stu_cap = float(stu_p.cap)
                    used_excl = np.zeros_like(mn_earned_ssi, dtype=np.float64)
                    c_used_excl = np.zeros_like(mn_earned_ssi, dtype=np.float64)
                    cur_m = target_period.start.month
                    sim_s = getattr(person, "simulation", None)
                    ssi_h_s = (
                        person.get_holder("ssi")
                        if sim_s is not None
                        and "ssi" in sim_s.tax_benefit_system.variables
                        else None
                    )
                    ssi_in_ps = (
                        set(ssi_h_s.get_input_periods(branch_name=branch_name))
                        & set(ssi_h_s.get_known_periods(branch_name=branch_name))
                        if ssi_h_s is not None
                        else set()
                    )
                    prev_q_e_used = np.zeros_like(mn_earned_ssi, dtype=np.float64)
                    c_prev_q_e_used = np.zeros_like(mn_earned_ssi, dtype=np.float64)
                    for prev_m in range(1, cur_m):
                        if (prev_m - 1) % 3 == 0:
                            prev_q_e_used = np.zeros_like(
                                mn_earned_ssi, dtype=np.float64
                            )
                            c_prev_q_e_used = np.zeros_like(
                                mn_earned_ssi, dtype=np.float64
                            )
                        prev_p = target_period.offset(prev_m - cur_m, "month")
                        # Under SSA POMS SI 00820.510, private-pay institutional
                        # months before eligibility do NOT consume the annual
                        # $9,730 student cap. Count only prior months inside
                        # the active multi-month budget period, explicitly
                        # flagged prior-month eligibility, or explicit SSI.
                        prev_in_scope = (
                            np.asarray(
                                person(
                                    "medicaid_ltss_prior_month_student_exclusion_eligible",
                                    prev_p,
                                ),
                                dtype=bool,
                            )
                            | (person("medicaid_ltss_ssi_income", prev_p) > 0)
                            | receives_ssi_for_period(
                                person, prev_p, branch_name=branch_name
                            )
                            | np.asarray(
                                person(
                                    "medicaid_ltss_has_section_1619b_ssi_status",
                                    prev_p,
                                ),
                                dtype=bool,
                            )
                        )
                        if prev_p in ssi_in_ps:
                            prev_in_scope = prev_in_scope | (person("ssi", prev_p) > 0)
                        elif prev_p.this_year in ssi_in_ps:
                            prev_in_scope = prev_in_scope | (
                                person("ssi", prev_p.this_year) > 0
                            )
                        if (
                            in_budget_mask is not None
                            and budget_start_period is not None
                            and prev_p.start >= budget_start_period.start
                        ):
                            prev_in_scope = prev_in_scope | in_budget_mask
                        prev_in_scope_c = (
                            np.asarray(
                                person.marital_unit.any(prev_in_scope), dtype=bool
                            )
                            if return_components
                            else prev_in_scope
                        )
                        prev_reg = np.asarray(
                            person(
                                "medicaid_ltss_is_ssi_regularly_attending_student",
                                prev_p,
                            ),
                            dtype=bool,
                        )
                        prev_reg_exp = np.asarray(
                            person(
                                "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker",
                                prev_p,
                            ),
                            dtype=bool,
                        )
                        prev_ft = np.asarray(
                            person("is_full_time_student", prev_p.this_year),
                            dtype=bool,
                        )
                        prev_attending = np.where(
                            prev_reg_exp, prev_reg, prev_reg | prev_ft
                        )
                        prev_age, _ = compute_ltss_month_age(
                            person, prev_p, branch_name=branch_name
                        )
                        prev_elig = (
                            stu_state_mask
                            & prev_in_scope
                            & prev_attending
                            & stu_bd
                            & (prev_age < stu_p.age_limit)
                        )
                        prev_elig_c = (
                            stu_state_mask
                            & prev_in_scope_c
                            & prev_attending
                            & stu_bd_couple
                            & (prev_age < stu_p.age_limit)
                        )
                        # 20 CFR § 416.1112(c)(2)-(3): deduct qualifying
                        # infrequent/irregular earned income (up to $30/quarter)
                        # in MI, WI, and RI BEFORE computing prior-month student
                        # exclusion cap consumption.
                        prev_inf_e_cap = float(
                            parameters(
                                prev_p
                            ).gov.ssa.ssi.income.exclusions.infrequent_or_irregular.earned_quarterly_cap
                        )
                        prev_inf_e_raw = np.where(
                            ssi_infreq_excl_mask,
                            _recover_cents(
                                max_(
                                    person(
                                        "medicaid_ltss_infrequent_or_irregular_earned_income",
                                        prev_p,
                                    ),
                                    0,
                                )
                            ),
                            0.0,
                        )
                        prev_inf_e = np.minimum(
                            prev_inf_e_raw,
                            np.maximum(prev_inf_e_cap - prev_q_e_used, 0.0),
                        )
                        prev_q_e_used = prev_q_e_used + prev_inf_e
                        prev_e_gross = _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_qit_adjusted_earned_income",
                                    prev_p,
                                ),
                                0,
                            )
                        )
                        prev_e = np.where(
                            prev_elig,
                            np.maximum(prev_e_gross - prev_inf_e, 0.0),
                            0.0,
                        )
                        prev_ex = np.minimum(
                            np.minimum(stu_mo, prev_e),
                            np.maximum(stu_cap - used_excl, 0.0),
                        )
                        used_excl = used_excl + prev_ex
                        if return_components:
                            c_prev_inf_e = np.minimum(
                                np.asarray(
                                    person.marital_unit.sum(prev_inf_e_raw),
                                    dtype=np.float64,
                                ),
                                np.maximum(prev_inf_e_cap - c_prev_q_e_used, 0.0),
                            )
                            c_prev_q_e_used = c_prev_q_e_used + c_prev_inf_e
                            prev_rday = np.asarray(
                                person(
                                    "medicaid_ltss_infrequent_or_irregular_earned_income_receipt_day",
                                    prev_p,
                                ),
                                dtype=np.int64,
                            )
                            prev_stu_inf_sum = np.asarray(
                                person.marital_unit.sum(
                                    np.where(prev_elig_c, prev_inf_e_raw, 0.0)
                                ),
                                dtype=np.float64,
                            )
                            prev_nonstu_inf_sum = np.asarray(
                                person.marital_unit.sum(
                                    np.where(~prev_elig_c, prev_inf_e_raw, 0.0)
                                ),
                                dtype=np.float64,
                            )
                            prev_stu_day = np.asarray(
                                person.marital_unit.min(
                                    np.where(
                                        prev_elig_c
                                        & (prev_inf_e_raw > 0)
                                        & (prev_rday > 0),
                                        prev_rday,
                                        99,
                                    )
                                ),
                                dtype=np.int64,
                            )
                            prev_nonstu_day = np.asarray(
                                person.marital_unit.min(
                                    np.where(
                                        (~prev_elig_c)
                                        & (prev_inf_e_raw > 0)
                                        & (prev_rday > 0),
                                        prev_rday,
                                        99,
                                    )
                                ),
                                dtype=np.int64,
                            )
                            prev_stu_first = (prev_stu_day < prev_nonstu_day) & (
                                prev_stu_day < 99
                            )
                            c_prev_stu_inf_share = np.where(
                                prev_stu_first,
                                np.minimum(prev_stu_inf_sum, c_prev_inf_e),
                                np.minimum(
                                    prev_stu_inf_sum,
                                    np.maximum(c_prev_inf_e - prev_nonstu_inf_sum, 0.0),
                                ),
                            )
                            c_prev_stu_e = np.maximum(
                                np.asarray(
                                    person.marital_unit.sum(
                                        np.where(prev_elig_c, prev_e_gross, 0.0)
                                    ),
                                    dtype=np.float64,
                                )
                                - c_prev_stu_inf_share,
                                0.0,
                            )
                            c_prev_ex = np.minimum(
                                np.minimum(stu_mo, c_prev_stu_e),
                                np.maximum(stu_cap - c_used_excl, 0.0),
                            )
                            c_used_excl = c_used_excl + c_prev_ex
                    cur_stu_ex = np.minimum(
                        np.minimum(stu_mo, mn_earned_ssi),
                        np.maximum(stu_cap - used_excl, 0.0),
                    )
                    mn_student_excl = np.where(is_mn_student, cur_stu_ex, 0.0)
                    if return_components:
                        cur_rday = np.asarray(
                            person(
                                "medicaid_ltss_infrequent_or_irregular_earned_income_receipt_day",
                                target_period,
                            ),
                            dtype=np.int64,
                        )
                        cur_stu_inf_sum = np.asarray(
                            person.marital_unit.sum(
                                np.where(is_couple_student, cur_infreq_e_cand, 0.0)
                            ),
                            dtype=np.float64,
                        )
                        cur_nonstu_inf_sum = np.asarray(
                            person.marital_unit.sum(
                                np.where(~is_couple_student, cur_infreq_e_cand, 0.0)
                            ),
                            dtype=np.float64,
                        )
                        cur_stu_day = np.asarray(
                            person.marital_unit.min(
                                np.where(
                                    is_couple_student
                                    & (cur_infreq_e_cand > 0)
                                    & (cur_rday > 0),
                                    cur_rday,
                                    99,
                                )
                            ),
                            dtype=np.int64,
                        )
                        cur_nonstu_day = np.asarray(
                            person.marital_unit.min(
                                np.where(
                                    (~is_couple_student)
                                    & (cur_infreq_e_cand > 0)
                                    & (cur_rday > 0),
                                    cur_rday,
                                    99,
                                )
                            ),
                            dtype=np.int64,
                        )
                        # Under SSA POMS SI 00810.410, apply the shared $30
                        # quarterly exclusion in chronological receipt order;
                        # when receipt day is unspecified or tied, allocate to
                        # the non-student spouse first (most favorable).
                        cur_stu_first = (cur_stu_day < cur_nonstu_day) & (
                            cur_stu_day < 99
                        )
                        cur_stu_inf_share = np.where(
                            cur_stu_first,
                            np.minimum(cur_stu_inf_sum, couple_b9_infreq_e),
                            np.minimum(
                                cur_stu_inf_sum,
                                np.maximum(
                                    couple_b9_infreq_e - cur_nonstu_inf_sum, 0.0
                                ),
                            ),
                        )
                        cur_c_stu_e = np.maximum(
                            np.asarray(
                                person.marital_unit.sum(
                                    np.where(is_couple_student, mn_earned, 0.0)
                                ),
                                dtype=np.float64,
                            )
                            - cur_stu_inf_share,
                            0.0,
                        )
                        couple_student_excl = np.minimum(
                            np.minimum(stu_mo, cur_c_stu_e),
                            np.maximum(stu_cap - c_used_excl, 0.0),
                        )
            mn_earned_after_student = np.maximum(mn_earned_ssi - mn_student_excl, 0.0)
            mn_irwe = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_excluded_impairment_related_work_expenses",
                        target_period,
                    ),
                    0,
                )
            )
            # Federal SSI methodology (42 U.S.C. § 1396a(a)(10)(C)(i)(III),
            # 20 CFR § 416.1112(c)(8), RI 210-RICR-40-00-3 § 3.4.3(A)(7))
            # deducts Blind Work Expenses (BWE) AFTER halving remaining earned
            # income (governing over MI BEM 541's pre-halving order; see
            # us-mi:medicaid-ltss-bwe-deduction-order) and requires monthly
            # SSA age < 65 or qualifying prior blindness payments before age 65.
            is_blind_t = person("is_blind", target_period.this_year)
            aged_thr_t = parameters(
                target_period
            ).gov.ssa.ssi.eligibility.aged_threshold
            if cur_month_age is None:
                cur_month_age, _ = compute_ltss_month_age(
                    person, target_period, branch_name=branch_name
                )
            bwe_age_elig_t = (cur_month_age < aged_thr_t) | person(
                "medicaid_ltss_received_blind_payments_before_age_65",
                target_period,
            )
            bwe_elig_t = is_blind_t & bwe_age_elig_t
            raw_shared_bwe = _recover_cents(
                max_(
                    person("medicaid_ltss_blind_work_expenses", target_period),
                    0,
                )
            )
            shared_bwe = np.where(bwe_elig_t, raw_shared_bwe, 0.0)
            mi_specific_bwe = np.where(
                (st_t == st_vals.MI) & bwe_elig_t,
                _recover_cents(
                    max_(
                        person("mi_medicaid_ltss_blind_work_expenses", target_period),
                        0,
                    )
                ),
                0.0,
            )
            # KDHE MKEESM § 7241: Kansas Stage 1 preliminary independent-living
            # budget also applies the $300 BWE standard (for blind at any age)
            # and $100 IRWE standard (for non-blind disabled at any age) BEFORE
            # the $65 and 1/2 earned-income disregards whenever allowable work
            # expenses are reported (> 0).
            p_ks_mn_t = parameters(
                target_period
            ).gov.hhs.medicaid.eligibility.long_term_care.financial.ks.medically_needy
            ks_raw_irwe_t = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_impairment_related_work_expenses", target_period
                    ),
                    0,
                )
            )
            ks_s1_we_pre_half = np.where(
                st_t == st_vals.KS,
                np.where(
                    is_blind_t,
                    np.where(
                        raw_shared_bwe > 0.0,
                        np.maximum(
                            raw_shared_bwe, float(p_ks_mn_t.blind_work_expense_standard)
                        ),
                        0.0,
                    ),
                    np.where(
                        ks_raw_irwe_t > 0.0,
                        np.maximum(
                            ks_raw_irwe_t,
                            float(p_ks_mn_t.impairment_related_work_expense_standard),
                        ),
                        0.0,
                    ),
                ),
                0.0,
            )
            mn_irwe_eff = np.where(
                st_t == st_vals.KS,
                np.minimum(ks_s1_we_pre_half, mn_earned_after_student),
                mn_irwe,
            )
            mn_bwe = np.where(
                (st_t == st_vals.MI)
                | (st_t == st_vals.WI)
                | (st_t == st_vals.RI)
                | (st_t == st_vals.NC)
                | (st_t == st_vals.NE)
                | (st_t == st_vals.DC),
                shared_bwe + mi_specific_bwe,
                0.0,
            )
            # 477 Neb. Admin. Code ch. 22 § 005.01(B)(i)(2): blind and
            # blind-aged ABD clients in Nebraska deduct $85 (instead of $65)
            # from gross earned income before halving the remainder.
            ne_blind_earned_excl = float(
                parameters(
                    target_period
                ).gov.hhs.medicaid.eligibility.long_term_care.financial.ne.medically_needy.blind_earned_income_disregard
            )
            ne_is_blind_t = (st_t == st_vals.NE) & np.asarray(
                person("is_blind", target_period.this_year), dtype=bool
            )
            mn_earned_disregard = np.where(
                ne_is_blind_t, ne_blind_earned_excl, float(ssi_ex.earned)
            )
            mn_countable_earned = np.maximum(
                np.maximum(
                    mn_earned_after_student
                    - mn_irwe_eff
                    - mn_unused_general
                    - mn_earned_disregard,
                    0.0,
                )
                * (1.0 - float(ssi_ex.earned_share))
                - mn_bwe,
                0.0,
            )
            abd_mn_ci = mn_unearned - mn_unearned_disregard + mn_countable_earned

            ov_t = person("medicaid_ltss_countable_income_override", target_period)
            ov_res_t = person(
                "medicaid_ltss_countable_income_override_precision_residual",
                target_period,
            )
            dir_res_t = person(
                "medicaid_ltss_countable_income_precision_residual", target_period
            )
            ind_ov_t = person(
                "medicaid_ltss_individual_countable_income_override", target_period
            )
            ind_ov_res_t = person(
                "medicaid_ltss_individual_countable_income_precision_residual",
                target_period,
            )
            _sim_ab = getattr(person, "simulation", None)
            ci_abol_t = is_var_inactive(
                _sim_ab, parameters, target_period, "medicaid_ltss_countable_income"
            )
            ind_abol_t = is_var_inactive(
                _sim_ab,
                parameters,
                target_period,
                "medicaid_ltss_individual_countable_income",
            )
            has_ci_ov = (ov_t >= 0) & (not ci_abol_t)
            has_ind_ov = (ind_ov_t >= 0) & (not ind_abol_t)
            has_ov = has_ci_ov | has_ind_ov
            ov64 = np.where(
                has_ci_ov,
                _with_residual64(ov_t, ov_res_t),
                _with_residual64(ind_ov_t, ind_ov_res_t),
            )
            ind_ov64 = _with_residual64(ind_ov_t, ind_ov_res_t)
            countable_h = (
                person.get_holder("medicaid_ltss_countable_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            ind_h = (
                person.get_holder("medicaid_ltss_individual_countable_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            countable_known = (
                set(countable_h.get_known_periods())
                if countable_h is not None
                else set()
            )
            ind_known = set(ind_h.get_known_periods()) if ind_h is not None else set()
            direct_holder_override = (
                countable_h is not None
                and target_period
                in (
                    set(countable_h.get_input_periods(branch_name=branch_name))
                    & countable_known
                )
            ) or (
                ind_h is not None
                and target_period
                in (set(ind_h.get_input_periods(branch_name=branch_name)) & ind_known)
            )
            no_gross = (mn_earned == 0.0) & (mn_unearned_gross == 0.0)
            if direct_holder_override:
                inc_t = _with_residual64(
                    person("medicaid_ltss_countable_income", target_period),
                    dir_res_t,
                )
                _ci_mk_sim = getattr(person, "simulation", None)
                _ci_mk_h = (
                    person.get_holder("medicaid_ltss_countable_income_explicit_marker")
                    if _ci_mk_sim is not None
                    and "medicaid_ltss_countable_income_explicit_marker"
                    in _ci_mk_sim.tax_benefit_system.variables
                    else None
                )
                _ci_mk_in = _ci_mk_h is not None and (
                    target_period
                    in set(_ci_mk_h.get_input_periods(branch_name=branch_name))
                )
                if _ci_mk_in:
                    per_person_direct = np.asarray(
                        person(
                            "medicaid_ltss_countable_income_explicit_marker",
                            target_period,
                        ),
                        dtype=bool,
                    )
                else:
                    per_person_direct = no_gross & (inc_t > 0.0)
                abd_mn_ci = np.where(
                    per_person_direct & (~has_ov) & (no_gross | (st_t != st_vals.VA)),
                    np.maximum(inc_t - general_excl, 0.0),
                    abd_mn_ci,
                )
            if np.any(has_ov):
                abd_mn_ci = np.where(
                    has_ov & (no_gross | (st_t != st_vals.VA)),
                    np.maximum(ov64 - general_excl, 0.0),
                    abd_mn_ci,
                )
            exp_t = max_(
                person("medicaid_ltss_medically_needy_expenses", target_period), 0
            )
            exp_res_t = person(
                "medicaid_ltss_medically_needy_expenses_precision_residual",
                target_period,
            )
            # In one-month calendar-month spenddown states (MI BEM 545, WI MEH
            # 27.6, RI 210-RICR-50-00-2 § 2.5(B)(4), LA/WV/MD), prevent a prior
            # month's cost of care or precision residual from carrying forward
            # unless cost_of_care has an active reform calculation.
            coc_explicit = person(
                "medicaid_ltss_cost_of_care_explicit_marker", target_period
            )
            coc_reformed64 = eval_reformed_sparse_var_core(
                person,
                target_period,
                parameters,
                "medicaid_ltss_cost_of_care",
                branch_name=branch_name,
            )
            coc_has_calc = (coc_reformed64 is not None) or _has_active_calculation(
                "medicaid_ltss_cost_of_care", target_period
            )
            coc_single_month_state = (
                (st_t == st_vals.MI)
                | (st_t == st_vals.WI)
                | (st_t == st_vals.RI)
                | (st_t == st_vals.LA)
                | (st_t == st_vals.WV)
                | (st_t == st_vals.MD)
                | (st_t == st_vals.NC)
                | (st_t == st_vals.KS)
                | (st_t == st_vals.NE)
                | (st_t == st_vals.UT)
                | (st_t == st_vals.MT)
                | (st_t == st_vals.ND)
                | (st_t == st_vals.MA)
                | (st_t == st_vals.MN)
                | (st_t == st_vals.MO)
                | (st_t == st_vals.CT)
                | (st_t == st_vals.IL)
                | (st_t == st_vals.ME)
                | (st_t == st_vals.NH)
                | (st_t == st_vals.VT)
                | (st_t == st_vals.HI)
                | (st_t == st_vals.CA)
                | (st_t == st_vals.NY)
                | (st_t == st_vals.DC)
            )
            mn_exp64 = _with_residual64(exp_t, exp_res_t)
            if coc_reformed64 is not None:
                coc64 = np.maximum(coc_reformed64, 0.0)
            else:
                coc_t = np.where(
                    coc_single_month_state & ~coc_explicit & (not coc_has_calc),
                    0.0,
                    max_(person("medicaid_ltss_cost_of_care", target_period), 0),
                )
                coc_res_t = np.where(
                    ~coc_explicit & (coc_single_month_state | coc_has_calc),
                    0.0,
                    person(
                        "medicaid_ltss_cost_of_care_precision_residual", target_period
                    ),
                )
                coc64 = _with_residual64(coc_t, coc_res_t)
            if return_components:
                # 42 U.S.C. § 1382a(b)(3) & SSA POMS SI 00820.510 B.1: apply
                # couple-shared quarterly infrequent/irregular caps ($60/$30)
                # and the single couple student earned-income exclusion cap to
                # the marital unit's combined income rather than once per spouse.
                mn_un_pre_infreq_base = np.maximum(
                    mn_unearned_gross
                    - mn_va_aa_eff
                    - mn_fed_non_inc
                    - mn_ri_ltci
                    - mn_ri_va_reduced
                    - mn_b9_int_div
                    - mn_wi_ss_cola,
                    0.0,
                )
                mn_sl_pre = np.minimum(
                    _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_state_local_needs_based_assistance",
                                target_period,
                            ),
                            0,
                        )
                    ),
                    mn_un_pre_infreq_base,
                )
                mn_un_pre_infreq = np.where(
                    excl_state_local_nb,
                    np.maximum(mn_un_pre_infreq_base - mn_sl_pre, 0.0),
                    mn_un_pre_infreq_base,
                )
                mn_un_pre_infreq = np.maximum(mn_un_pre_infreq - mn_mi_fip_rca, 0.0)
                couple_comb_un = np.maximum(
                    np.asarray(
                        person.marital_unit.sum(mn_un_pre_infreq), dtype=np.float64
                    )
                    - couple_b9_infreq_u,
                    0.0,
                )
                couple_comb_ea = np.maximum(
                    np.asarray(person.marital_unit.sum(mn_earned), dtype=np.float64)
                    - couple_b9_infreq_e
                    - couple_student_excl,
                    0.0,
                )
                return (
                    abd_mn_ci - mn_exp64 - coc64,
                    abd_mn_ci,
                    coc64,
                    mn_exp64,
                    (
                        couple_comb_un,
                        mn_needs_based_bar,
                        couple_comb_ea,
                        mn_irwe,
                        mn_bwe,
                    ),
                )
            direct_ci_in = (
                countable_h is not None
                and target_period
                in countable_h.get_input_periods(branch_name=branch_name)
            )
            direct_ind_in = (
                ind_h is not None
                and target_period in ind_h.get_input_periods(branch_name=branch_name)
            )
            ci_mk = np.asarray(
                person("medicaid_ltss_countable_income_explicit_marker", target_period),
                dtype=bool,
            )
            ind_mk = np.asarray(
                person(
                    "medicaid_ltss_individual_countable_income_explicit_marker",
                    target_period,
                ),
                dtype=bool,
            )
            _reformed_md_ci = eval_reformed_sparse_var_core(
                person,
                target_period,
                parameters,
                "medicaid_ltss_countable_income",
                branch_name=branch_name,
            )
            _reformed_md_ind = eval_reformed_sparse_var_core(
                person,
                target_period,
                parameters,
                "medicaid_ltss_individual_countable_income",
                branch_name=branch_name,
            )
            ci_reformed = _reformed_md_ci is not None
            ind_ci_reformed = _reformed_md_ind is not None

            # Scope aggregate-only countable-income reform selection to Maryland
            # and Batch 11 medically needy states (NC, KS, NE) so Wisconsin's
            # gross-income Monthly Need test keeps using reported gross income.
            _b11_st_t = (
                (st_t == st_vals.NC)
                | (st_t == st_vals.KS)
                | (st_t == st_vals.NE)
                | (st_t == st_vals.UT)
                | (st_t == st_vals.MT)
                | (st_t == st_vals.ND)
                | (st_t == st_vals.MA)
                | (st_t == st_vals.MN)
                | (st_t == st_vals.MO)
                | (st_t == st_vals.CT)
                | (st_t == st_vals.IL)
                | (st_t == st_vals.ME)
                | (st_t == st_vals.NH)
                | (st_t == st_vals.VT)
                | (st_t == st_vals.HI)
            )
            _ref_ci_st = (st_t == st_vals.MD) | _b11_st_t
            if _reformed_md_ci is not None:
                abd_mn_ci = np.where(
                    _b11_st_t & (~has_ov),
                    np.maximum(_reformed_md_ci - general_excl, 0.0),
                    abd_mn_ci,
                )
            elif _reformed_md_ind is not None:
                abd_mn_ci = np.where(
                    _b11_st_t & (~has_ov),
                    np.maximum(_reformed_md_ind - general_excl, 0.0),
                    abd_mn_ci,
                )
            base_gross_ci = np.where(
                st_t == st_vals.NH,
                mn_earned_ssi + mn_unearned,
                mn_earned + mn_unearned,
            )
            if _reformed_md_ci is not None:
                wi_gross_ci = np.where(_ref_ci_st, _reformed_md_ci, base_gross_ci)
            elif _reformed_md_ind is not None:
                wi_gross_ci = np.where(_ref_ci_st, _reformed_md_ind, base_gross_ci)
            else:
                wi_gross_ci = base_gross_ci
            # Preserve MD seasonal/irregular earnings projection (COMAR
            # 10.09.24.07F(4) & Manual Section 1000 p. 11: half annual / 6 =
            # annual / 12) strictly inside Maryland's available-income budget
            # (never altering federal 300% gross cap routing under 42 CFR
            # § 435.1005 & 20 CFR § 416.1111).
            md_seasonal_raw_t = _recover_cents(
                person(
                    "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income",
                    target_period.this_year,
                )
            )
            has_md_seasonal_t = (
                (st_t == st_vals.MD)
                & (md_seasonal_raw_t >= 0)
                & (not ci_reformed)
                & (not ind_ci_reformed)
            )
            if np.any(has_md_seasonal_t):
                wi_gross_ci = np.where(
                    has_md_seasonal_t,
                    np.maximum(md_seasonal_raw_t * 0.5 / 6.0, 0.0) + mn_unearned,
                    wi_gross_ci,
                )
            if direct_ind_in and not ind_abol_t:
                ind_dir64 = _with_residual64(
                    person("medicaid_ltss_individual_countable_income", target_period),
                    ind_ov_res_t,
                )
                use_ind_dir = (
                    ind_mk if np.any(ind_mk) else np.ones_like(has_ov, dtype=bool)
                ) & ~((st_t == st_vals.MD) & ci_reformed)
                wi_gross_ci = np.where(
                    use_ind_dir, np.maximum(ind_dir64, 0.0), wi_gross_ci
                )
            if direct_ci_in and not ci_abol_t:
                ci_dir64 = _with_residual64(
                    person("medicaid_ltss_countable_income", target_period),
                    ov_res_t,
                )
                use_ci_dir = (
                    ci_mk if np.any(ci_mk) else np.ones_like(has_ov, dtype=bool)
                ) & ~((st_t == st_vals.MD) & ci_reformed)
                wi_gross_ci = np.where(
                    use_ci_dir, np.maximum(ci_dir64, 0.0), wi_gross_ci
                )
            wi_gross_ci = np.where(
                has_ci_ov,
                np.maximum(_with_residual64(ov_t, ov_res_t), 0.0),
                np.where(
                    has_ind_ov & ~((st_t == st_vals.MD) & ci_reformed),
                    np.maximum(ind_ov64, 0.0),
                    wi_gross_ci,
                ),
            )
            if return_b11_details:
                # Shared Title II Social Security COLA disregard for 100%-FPL
                # categorically needy ABD groups in NC (42 U.S.C.
                # §§ 1396a(m)(2)(C), 1396d(p)(2)(D); NC DHHS Change Notice
                # 03-26 continuing-beneficiary disregard in April+) and NE
                # (42 U.S.C. § 1396d(p)(2)(D)(ii) statutory Jan-Feb window, or
                # Mar if 100%-FPL has not yet updated above prior Dec).
                # Subtracted from unearned income BEFORE allocating the $20
                # general disregard so any unused portion spills over to earned
                # income before $65/$85 and halving (477 NAC ch. 22 § 005).
                b11_cn_cola = np.zeros_like(mn_unearned, dtype=np.float64)
                if np.any((st_t == st_vals.NC) | (st_t == st_vals.NE)):
                    from policyengine_core import periods as pe_periods

                    def _derive_b11_ss_cola():
                        prev_dec_p = pe_periods.period(
                            f"{target_period.start.year - 1}-12"
                        )
                        ss_cur_yr = np.maximum(
                            np.asarray(
                                person("social_security", target_period.this_year),
                                dtype=np.float64,
                            ),
                            0.0,
                        )
                        if not np.any(ss_cur_yr > 0.0):
                            return np.zeros(person.count, dtype=np.float64)
                        ss_cur_mo = ss_cur_yr / MONTHS_IN_YEAR
                        prev_yr = prev_dec_p.this_year
                        sim_c = getattr(person, "simulation", None)
                        has_prev_ss = False
                        if sim_c is not None:
                            for _ss_v in (
                                "social_security",
                                "social_security_retirement",
                                "social_security_disability",
                                "social_security_dependents",
                                "social_security_survivors",
                                "social_security_retirement_reported",
                                "social_security_disability_reported",
                                "social_security_dependents_reported",
                                "social_security_survivors_reported",
                            ):
                                if _ss_v in sim_c.tax_benefit_system.variables:
                                    _ss_h = person.get_holder(_ss_v)
                                    if prev_yr in (
                                        set(
                                            _ss_h.get_input_periods(
                                                branch_name=branch_name
                                            )
                                        )
                                        & set(
                                            _ss_h.get_known_periods(
                                                branch_name=branch_name
                                            )
                                        )
                                    ):
                                        has_prev_ss = True
                                        break
                        ss_prev_mk_h = (
                            person.get_holder(
                                "medicaid_ltss_social_security_explicit_marker"
                            )
                            if sim_c is not None
                            and "medicaid_ltss_social_security_explicit_marker"
                            in sim_c.tax_benefit_system.variables
                            else None
                        )
                        has_prev_ss_mk = ss_prev_mk_h is not None and (
                            prev_yr
                            in (
                                set(
                                    ss_prev_mk_h.get_input_periods(
                                        branch_name=branch_name
                                    )
                                )
                                & set(
                                    ss_prev_mk_h.get_known_periods(
                                        branch_name=branch_name
                                    )
                                )
                            )
                        )
                        cola_r = float(parameters(prev_dec_p).gov.ssa.cola_history.rate)
                        # Under SSA's payable-benefit rounding rule (42 U.S.C.
                        # § 415(i)(2)(A)(ii); ssa.gov/OACT/COLA/colaapplic.html),
                        # payable monthly benefits are truncated down to the
                        # lower whole dollar: C = floor(P * (1 + r)), so for any
                        # whole-dollar current benefit C the payable COLA is
                        # floor(C * r / (1 + r)) rather than fractional float
                        # division (e.g. $1,350 -> $1,387 yields $37, not $37.78).
                        cola_cont = (
                            ss_cur_mo * cola_r / (1.0 + cola_r)
                            if cola_r > 0.0
                            else np.zeros_like(ss_cur_mo, dtype=np.float64)
                        )
                        is_whole_dollar_ss = (
                            np.abs(ss_cur_mo - np.round(ss_cur_mo)) < 1e-6
                        )
                        cola_est = (
                            np.where(
                                is_whole_dollar_ss,
                                np.floor(cola_cont + 1e-9),
                                cola_cont,
                            )
                            if cola_r > 0.0
                            else np.zeros_like(ss_cur_mo, dtype=np.float64)
                        )
                        cola_max = (
                            np.maximum(
                                ss_cur_mo - np.floor(ss_cur_mo / (1.0 + cola_r) + 1e-9),
                                cola_cont,
                            )
                            if cola_r > 0.0
                            else np.zeros_like(ss_cur_mo, dtype=np.float64)
                        )
                        if has_prev_ss or has_prev_ss_mk:
                            ss_prev_mo = (
                                np.maximum(
                                    np.asarray(
                                        person("social_security", prev_yr),
                                        dtype=np.float64,
                                    ),
                                    0.0,
                                )
                                / MONTHS_IN_YEAR
                            )
                            ss_prev_cola_cap = np.minimum(
                                np.maximum(ss_cur_mo - ss_prev_mo, 0.0), cola_max
                            )
                            if has_prev_ss_mk:
                                ss_prev_explicit = np.asarray(
                                    person(
                                        "medicaid_ltss_social_security_explicit_marker",
                                        prev_yr,
                                    ),
                                    dtype=bool,
                                )
                                return np.where(
                                    ss_prev_explicit,
                                    np.where(ss_prev_mo > 0.0, ss_prev_cola_cap, 0.0),
                                    cola_est,
                                )
                            return np.where(ss_prev_mo > 0.0, ss_prev_cola_cap, 0.0)
                        return cola_est

                    b11_prev_dec = pe_periods.period(
                        f"{target_period.start.year - 1}-12"
                    )
                    b11_fin_cur = parameters(
                        target_period
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial
                    b11_fin_prev = parameters(
                        b11_prev_dec
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial
                    b11_cola_auto = None
                    if np.any(st_t == st_vals.NC):
                        nc_cola_raw = _recover_cents(
                            person(
                                "nc_medicaid_ltss_social_security_cola_disregard",
                                target_period,
                            )
                        )
                        cur_nc_cn = float(
                            b11_fin_cur.nc.medically_needy.categorically_needy_income_level
                        )
                        prev_nc_cn = float(
                            b11_fin_prev.nc.medically_needy.categorically_needy_income_level
                        )
                        nc_in_window = (target_period.start.month in (1, 2, 3)) and (
                            cur_nc_cn <= prev_nc_cn
                        )
                        nc_is_continuing = ~np.asarray(
                            person(
                                "medicaid_ltss_is_initial_eligibility_determination",
                                target_period,
                            ),
                            dtype=bool,
                        )
                        # NC Change Notice 03-26 (Feb. 3, 2026): continuing-
                        # beneficiary COLA protection ends permanently once the
                        # beneficiary becomes eligible without the disregard in
                        # any prior post-FPL-update month (e.g. April).
                        nc_cola_expired = np.zeros(person.count, dtype=bool)
                        if (
                            not nc_in_window
                            and target_period.start.month >= 5
                            and np.any((st_t == st_vals.NC) & nc_is_continuing)
                        ):
                            for _prev_m in range(4, target_period.start.month):
                                _prev_mp = pe_periods.period(
                                    f"{target_period.start.year}-{_prev_m:02d}"
                                )
                                _prev_nc_lim = float(
                                    parameters(
                                        _prev_mp
                                    ).gov.hhs.medicaid.eligibility.long_term_care.financial.nc.medically_needy.categorically_needy_income_level
                                )
                                if _prev_nc_lim <= prev_nc_cn:
                                    continue
                                _, _prev_ci, _, _, _prev_gross = _abd_mn_month_balance(
                                    _prev_mp
                                )
                                _prev_is_init = np.asarray(
                                    person(
                                        "medicaid_ltss_is_initial_eligibility_determination",
                                        _prev_mp,
                                    ),
                                    dtype=bool,
                                )
                                _prev_had_income = _prev_gross > 0.0
                                _prev_elig_no_cola = _prev_had_income & (
                                    np.round(np.maximum(_prev_ci, 0.0), 6)
                                    <= np.round(_prev_nc_lim, 6)
                                )
                                nc_cola_expired = nc_cola_expired | (
                                    (st_t == st_vals.NC)
                                    & (_prev_elig_no_cola | _prev_is_init)
                                )
                        nc_cola_elig = nc_in_window | (
                            nc_is_continuing & (~nc_cola_expired)
                        )
                        if np.any((st_t == st_vals.NC) & nc_cola_elig):
                            b11_cola_auto = _derive_b11_ss_cola()
                            b11_cn_cola = b11_cn_cola + np.where(
                                (st_t == st_vals.NC) & nc_cola_elig,
                                np.where(
                                    nc_cola_raw >= 0.0, nc_cola_raw, b11_cola_auto
                                ),
                                0.0,
                            )
                    if np.any(st_t == st_vals.NE):
                        ne_cola_raw = _recover_cents(
                            person(
                                "ne_medicaid_ltss_social_security_cola_disregard",
                                target_period,
                            )
                        )
                        cur_ne_cn = float(
                            b11_fin_cur.ne.medically_needy.categorically_needy_income_level
                        )
                        prev_ne_cn = float(
                            b11_fin_prev.ne.medically_needy.categorically_needy_income_level
                        )
                        ne_in_window = (target_period.start.month in (1, 2)) or (
                            target_period.start.month == 3 and cur_ne_cn <= prev_ne_cn
                        )
                        if ne_in_window:
                            if b11_cola_auto is None:
                                b11_cola_auto = _derive_b11_ss_cola()
                            b11_cn_cola = b11_cn_cola + np.where(
                                st_t == st_vals.NE,
                                np.where(
                                    ne_cola_raw >= 0.0, ne_cola_raw, b11_cola_auto
                                ),
                                0.0,
                            )

                cn_unearned = np.maximum(mn_unearned - b11_cn_cola, 0.0)
                cn_unearned_disregard = np.minimum(
                    np.maximum(cn_unearned - mn_needs_based_bar, 0.0),
                    general_excl,
                )
                cn_unused_general = np.maximum(
                    general_excl - cn_unearned_disregard, 0.0
                )
                cn_countable_earned = np.maximum(
                    np.maximum(
                        mn_earned_after_student
                        - mn_irwe
                        - cn_unused_general
                        - mn_earned_disregard,
                        0.0,
                    )
                    * (1.0 - float(ssi_ex.earned_share))
                    - mn_bwe,
                    0.0,
                )
                b11_cn_ci = cn_unearned - cn_unearned_disregard + cn_countable_earned
                b11_ov_active = (
                    has_ci_ov
                    | has_ind_ov
                    | (
                        (ci_reformed | ind_ci_reformed)
                        & (
                            (_b11_st_t | (st_t == st_vals.MD))
                            | (np.abs(wi_gross_ci - base_gross_ci) > 1e-6)
                        )
                    )
                    | (
                        use_ci_dir
                        if (direct_ci_in and not ci_abol_t)
                        else np.zeros_like(has_ov, dtype=bool)
                    )
                    | (
                        use_ind_dir
                        if (direct_ind_in and not ind_abol_t)
                        else np.zeros_like(has_ov, dtype=bool)
                    )
                )
                b11_cn_ci = np.where(
                    b11_ov_active,
                    np.maximum(abd_mn_ci - b11_cn_cola, 0.0),
                    b11_cn_ci,
                )
                return (
                    abd_mn_ci - mn_exp64 - coc64,
                    abd_mn_ci,
                    coc64,
                    mn_exp64,
                    wi_gross_ci,
                    mn_earned_ssi,
                    mn_irwe,
                    mn_bwe,
                    b11_ov_active,
                    b11_cn_ci,
                    mn_b9_int_div,
                )
            return (
                abd_mn_ci - mn_exp64 - coc64,
                abd_mn_ci,
                coc64,
                mn_exp64,
                wi_gross_ci,
            )

        va_group = person("va_medicaid_ltss_locality_group", period)
        va_groups = va_group.possible_values
        va_mn_limit = select(
            [
                va_group == va_groups.GROUP_I,
                va_group == va_groups.GROUP_II,
                va_group == va_groups.GROUP_III,
            ],
            [
                float(p.va.medically_needy.income_level.GROUP_I),
                float(p.va.medically_needy.income_level.GROUP_II),
                float(p.va.medically_needy.income_level.GROUP_III),
            ],
            default=float(p.va.medically_needy.income_level.GROUP_I),
        )
        (
            cur_month_balance,
            cur_abd_mn_ci,
            cur_coc64,
            cur_mn_exp64,
            cur_wi_gross_ci,
            cur_mn_earned64,
            cur_mn_irwe64,
            cur_mn_bwe64,
            cur_b11_ov_active,
            cur_b11_cn_ci,
            cur_b11_int_div64,
        ) = _abd_mn_month_balance(period, return_b11_details=True)
        va_institutional_mn_eligible = (
            (state == states.VA)
            & (setting == settings.INSTITUTIONAL)
            & (
                np.round(np.maximum(cur_month_balance, 0.0), 6)
                <= np.round(va_mn_limit, 6)
            )
        )
        pa_mn_active = (
            (state == states.PA)
            & (setting == settings.INSTITUTIONAL)
            & (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
        )
        if np.any(pa_mn_active):
            pa_six_month_balance = cur_month_balance.copy()
            pa_six_month_limit = float(p.pa.medically_needy.income_level)
            for offset in range(1, 6):
                m_period = period.offset(offset, "month")
                pa_six_month_balance = (
                    pa_six_month_balance + _abd_mn_month_balance(m_period)[0]
                )
                pa_six_month_limit += float(
                    parameters(
                        m_period
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial.pa.medically_needy.income_level
                )
            pa_institutional_mn_eligible = pa_mn_active & (
                np.round(np.maximum(pa_six_month_balance, 0.0), 6)
                <= np.round(pa_six_month_limit, 6)
            )
        else:
            pa_institutional_mn_eligible = np.zeros_like(
                va_institutional_mn_eligible, dtype=bool
            )
        # Michigan (BEM 166, BEM 541, BEM 545, RFT 240; 42 U.S.C.
        # § 1396a(a)(10)(C)(i)(III); 20 CFR § 416.1112(c)(3),(6),(8)):
        # Group 2 ABD medically needy spenddown compares SSI-disregarded
        # income (student exclusion, $20 general, $65 + IRWE + 1/2 earned,
        # and post-halving BWE per federal SSI methodology overriding BEM 541's
        # pre-halving order) less medical expenses and calendar-month cost of
        # care against the applicant's county shelter area PIL.
        mi_area = person("mi_medicaid_ltss_shelter_area", period)
        mi_areas = mi_area.possible_values
        mi_pil = select(
            [
                mi_area == mi_areas.AREA_I,
                mi_area == mi_areas.AREA_II,
                mi_area == mi_areas.AREA_III,
                mi_area == mi_areas.AREA_IV,
                mi_area == mi_areas.AREA_V,
                mi_area == mi_areas.AREA_VI,
            ],
            [
                float(p.mi.medically_needy.protected_income_level.AREA_I),
                float(p.mi.medically_needy.protected_income_level.AREA_II),
                float(p.mi.medically_needy.protected_income_level.AREA_III),
                float(p.mi.medically_needy.protected_income_level.AREA_IV),
                float(p.mi.medically_needy.protected_income_level.AREA_V),
                float(p.mi.medically_needy.protected_income_level.AREA_VI),
            ],
            default=float(p.mi.medically_needy.protected_income_level.AREA_I),
        )
        mi_institutional_mn_eligible = (
            (state == states.MI)
            & (setting == settings.INSTITUTIONAL)
            & (np.round(np.maximum(cur_month_balance, 0.0), 6) <= np.round(mi_pil, 6))
        )
        # Wisconsin (42 U.S.C. § 1396a(a)(10)(C)(i)(III), 42 U.S.C. § 1396a(r)(2),
        # 42 CFR § 435.601(f), Wis. Stat. § 49.47(4)(c)1.-2., Approved State
        # Plan WI-25-0005 pp. 88, 90, & 93, Approved Spenddown WI-19-0011 pp.
        # 29-30, MEH 24.3, 24.5.1, 24.6.1, & 39.4.1): approved ABD medically
        # needy State Plan uses SSI income methodology exclusively over a
        # 6-month budget period with the SSI-Related Medically Needy Income
        # Standard ($1,304.17/mo Jan 2026; $1,330.00/mo eff. Feb 1, 2026) and
        # projected Medicaid-rate institutional care (no independent DHS
        # Worksheet 04 bypass exists in the approved State Plan; see
        # us-wi:medicaid-ltss-monthly-need-vs-ssi-methodology).
        wi_mn_active = (
            (state == states.WI)
            & (setting == settings.INSTITUTIONAL)
            & (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
        )
        if np.any(wi_mn_active):
            wi_budget_months = int(p.wi.medically_needy.spenddown_budget_months)
            wi_start_offset = np.clip(
                np.asarray(
                    person("wi_medicaid_ltss_deductible_budget_start_offset", period),
                    dtype=np.int64,
                ),
                0,
                wi_budget_months - 1,
            )
            # WI MEH §§ 24.3, 24.5.1, 24.6.1, & 24.7 + 42 CFR § 435.831 +
            # Approved WI-19-0011 pp. 29-30 + WI-25-0005 p. 90:
            # 1. Sum ONLY positive monthly excesses above the SSI-related MNIL
            #    across the elected 6-month deductible period.
            # 2. The first month of a deductible period (`b_start`) may NOT be
            #    a month in which the applicant is asset-ineligible (MEH § 24.3),
            #    using Wisconsin's own CSRA floor ($50,000), b_start's calendar-
            #    year federal CSRA max ($157,920 in 2025 / $162,660 in 2026),
            #    and Wisconsin's own pre-October 1989 flag.
            # 3. Certification of `period` (`rel == 0`) counts ONLY medical
            #    expenses actually incurred on or before `period` (`rel <= 0`),
            #    plus incurred institutional/hospital care (`rel <= 0`) and
            #    qualifying projected Medicaid-rate NF/ICF-IID institutional
            #    care (`rel > 0` when not an acute hospital stay per WI-19-0011
            #    p. 30 & 42 CFR § 435.831(g)(1)).
            # 4. Known future income increases belong in the initial budget;
            #    only when wi_medicaid_ltss_deductible_already_notified is True
            #    at an earlier month c < s_off_i are post-determination income
            #    increases disregarded (WI-25-0005 p. 90 & MEH § 24.6.1).
            wi_ssi_method_ok = np.zeros_like(wi_mn_active, dtype=bool)
            for s_off in np.unique(wi_start_offset[wi_mn_active]):
                s_off_i = int(s_off)
                in_grp = wi_mn_active & (wi_start_offset == s_off_i)
                b_start = period.offset(-s_off_i, "month")
                start_assets_ok = np.ones_like(wi_mn_active, dtype=bool)
                if s_off_i > 0:
                    bs_p_fin = parameters(
                        b_start
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial
                    bs_au_bs = person("medicaid_ltss_assistance_unit_size", b_start)
                    bs_has_cs = person("medicaid_ltss_has_community_spouse", b_start)
                    bs_ssi_res_p = parameters(
                        b_start
                    ).gov.ssa.ssi.eligibility.resources.limit
                    bs_res_lim = np.where(
                        (bs_au_bs == 2) & ~bs_has_cs,
                        float(bs_ssi_res_p.couple),
                        float(bs_ssi_res_p.individual),
                    )
                    bs_res_cents = person(
                        "medicaid_ltss_countable_resources_cents", b_start
                    )
                    bs_sim = getattr(person, "simulation", None)
                    bs_own_cr_h = (
                        person.get_holder("medicaid_ltss_countable_resources")
                        if bs_sim is not None
                        else None
                    )
                    bs_own_cr_direct = bs_own_cr_h is not None and (
                        b_start
                        in bs_own_cr_h.get_input_periods(branch_name=branch_name)
                    )
                    bs_own_mk_h = (
                        person.get_holder(
                            "medicaid_ltss_countable_resources_explicit_marker"
                        )
                        if bs_sim is not None
                        and "medicaid_ltss_countable_resources_explicit_marker"
                        in bs_sim.tax_benefit_system.variables
                        else None
                    )
                    bs_own_mk_in = bs_own_mk_h is not None and (
                        b_start
                        in bs_own_mk_h.get_input_periods(branch_name=branch_name)
                    )
                    bs_own_cr_row = (
                        np.asarray(
                            person(
                                "medicaid_ltss_countable_resources_explicit_marker",
                                b_start,
                            ),
                            dtype=bool,
                        )
                        if bs_own_mk_in
                        else np.full(person.count, bs_own_cr_direct, dtype=bool)
                    )
                    bs_own_derived = _recover_cents(
                        person("medicaid_ltss_countable_resources", b_start)
                    )
                    bs_own_inv = _recover_cents(
                        person("medicaid_ltss_individual_countable_resources", b_start)
                    )
                    bs_own_inv_au = np.where(
                        bs_au_bs == 2,
                        person.marital_unit.sum(bs_own_inv),
                        bs_own_inv,
                    )
                    bs_own_fallback = np.where(
                        bs_own_cr_row,
                        bs_own_derived,
                        np.where(
                            bs_own_cr_direct,
                            bs_own_inv_au,
                            np.where(
                                b_start.start.year >= 2026,
                                bs_own_derived,
                                np.where(
                                    bs_own_derived > 0, bs_own_derived, bs_own_inv_au
                                ),
                            ),
                        ),
                    )
                    bs_own_res = np.where(
                        bs_res_cents >= 0,
                        np.asarray(bs_res_cents, dtype=np.float64) / 100.0,
                        bs_own_fallback,
                    )
                    bs_sp_cents = person(
                        "medicaid_ltss_community_spouse_countable_resources_cents",
                        b_start,
                    )
                    bs_sp_cr_h = (
                        person.get_holder(
                            "medicaid_ltss_community_spouse_countable_resources"
                        )
                        if bs_sim is not None
                        else None
                    )
                    bs_sp_cr_direct = bs_sp_cr_h is not None and (
                        b_start in bs_sp_cr_h.get_input_periods(branch_name=branch_name)
                    )
                    bs_sp_mk_h = (
                        person.get_holder(
                            "medicaid_ltss_community_spouse_countable_resources_explicit_marker"
                        )
                        if bs_sim is not None
                        and "medicaid_ltss_community_spouse_countable_resources_explicit_marker"
                        in bs_sim.tax_benefit_system.variables
                        else None
                    )
                    bs_sp_mk_in = bs_sp_mk_h is not None and (
                        b_start in bs_sp_mk_h.get_input_periods(branch_name=branch_name)
                    )
                    bs_sp_cr_row = (
                        np.asarray(
                            person(
                                "medicaid_ltss_community_spouse_countable_resources_explicit_marker",
                                b_start,
                            ),
                            dtype=bool,
                        )
                        if bs_sp_mk_in
                        else np.full(person.count, bs_sp_cr_direct, dtype=bool)
                    )
                    bs_sp_derived = _recover_cents(
                        person(
                            "medicaid_ltss_community_spouse_countable_resources",
                            b_start,
                        )
                    )
                    bs_rep_sp = person.marital_unit.nb_persons() == 2
                    bs_sp_inv_rep = person.marital_unit.sum(bs_own_inv) - bs_own_inv
                    bs_sp_inv_ext = _recover_cents(
                        person(
                            "medicaid_ltss_non_delaware_community_spouse_countable_resources",
                            b_start,
                        )
                    )
                    bs_sp_inv = np.where(
                        bs_has_cs,
                        np.where(bs_rep_sp, bs_sp_inv_rep, bs_sp_inv_ext),
                        0.0,
                    )
                    bs_sp_fallback = np.where(
                        bs_sp_cr_row,
                        bs_sp_derived,
                        np.where(
                            bs_sp_cr_direct,
                            bs_sp_inv,
                            np.where(
                                b_start.start.year >= 2026,
                                bs_sp_derived,
                                np.where(bs_sp_derived > 0, bs_sp_derived, bs_sp_inv),
                            ),
                        ),
                    )
                    bs_sp_res = np.where(
                        bs_sp_cents >= 0,
                        np.asarray(bs_sp_cents, dtype=np.float64) / 100.0,
                        bs_sp_fallback,
                    )
                    bs_csra = _recover_cents(person("medicaid_ltss_csra", b_start))
                    bs_csra_h = (
                        person.get_holder("medicaid_ltss_csra")
                        if bs_sim is not None
                        else None
                    )
                    bs_csra_direct = bs_csra_h is not None and (
                        b_start in bs_csra_h.get_input_periods(branch_name=branch_name)
                    )
                    bs_csra_mk_h = (
                        person.get_holder("medicaid_ltss_csra_explicit_marker")
                        if bs_sim is not None
                        and "medicaid_ltss_csra_explicit_marker"
                        in bs_sim.tax_benefit_system.variables
                        else None
                    )
                    bs_csra_mk_in = bs_csra_mk_h is not None and (
                        b_start
                        in bs_csra_mk_h.get_input_periods(branch_name=branch_name)
                    )
                    bs_csra_row = (
                        np.asarray(
                            person("medicaid_ltss_csra_explicit_marker", b_start),
                            dtype=bool,
                        )
                        if bs_csra_mk_in
                        else np.full(person.count, bs_csra_direct, dtype=bool)
                    )
                    bs_csra_reformed = False
                    if bs_sim is not None:
                        from policyengine_us.system import system as _b9_base_sys

                        _cv = bs_sim.tax_benefit_system.variables.get(
                            "medicaid_ltss_csra"
                        )
                        _bv = _b9_base_sys.variables.get("medicaid_ltss_csra")
                        _abol = getattr(
                            bs_sim.tax_benefit_system.parameters.gov, "abolitions", None
                        )
                        _is_ab = False
                        if _abol is not None and "medicaid_ltss_csra" in getattr(
                            _abol, "children", {}
                        ):
                            try:
                                _is_ab = bool(_abol.medicaid_ltss_csra(b_start.start))
                            except Exception:
                                _is_ab = False
                        if _cv is not None and _bv is not None:
                            _cf = _cv.get_formula(b_start)
                            _bf = _bv.get_formula(b_start)
                            _cv_end = getattr(_cv, "end", None)
                            _bv_end = getattr(_bv, "end", None)
                            _cv_end_cuts = _cv_end is not None and str(_cv_end) < str(
                                b_start.start
                            )
                            _bv_end_cuts = _bv_end is not None and str(_bv_end) < str(
                                b_start.start
                            )
                            bs_csra_reformed = (
                                _is_ab
                                or getattr(_cv, "is_neutralized", False)
                                or getattr(_cv, "is_deleted", False)
                                or bool(getattr(_cv, "adds", None))
                                or bool(getattr(_cv, "subtracts", None))
                                or getattr(_cv, "defined_for", None)
                                != getattr(_bv, "defined_for", None)
                                or getattr(_cv, "default_value", None)
                                != getattr(_bv, "default_value", None)
                                or _cv_end_cuts != _bv_end_cuts
                                or getattr(_cv, "uprating", None)
                                != getattr(_bv, "uprating", None)
                                or (
                                    _cf is not _bf
                                    and (
                                        _cf is None
                                        or _bf is None
                                        or getattr(_cf, "__code__", None)
                                        != getattr(_bf, "__code__", None)
                                    )
                                )
                            )
                    if not bs_csra_reformed and not np.all(bs_csra_row):
                        bs_snap_cents = person(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
                            b_start,
                        )
                        bs_snap_amt = np.where(
                            bs_snap_cents >= 0,
                            np.asarray(bs_snap_cents, dtype=np.float64) / 100.0,
                            _recover_cents(
                                person(
                                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                                    b_start,
                                )
                            ),
                        )
                        bs_wi_floor = max(
                            float(bs_p_fin.federal.csra.minimum),
                            float(bs_p_fin.wi.csra.minimum),
                        )
                        bs_csra_calc = np.minimum(
                            np.maximum(
                                bs_snap_amt
                                * float(bs_p_fin.federal.csra.snapshot_share),
                                bs_wi_floor,
                            ),
                            float(bs_p_fin.federal.csra.maximum),
                        )
                        bs_csra = np.where(bs_csra_row, bs_csra, bs_csra_calc)
                    bs_init = person(
                        "medicaid_ltss_is_initial_eligibility_determination", b_start
                    )
                    bs_await_cents = person(
                        "medicaid_ltss_csra_resources_awaiting_transfer_cents", b_start
                    )
                    bs_await_raw = np.where(
                        bs_await_cents >= 0,
                        np.asarray(bs_await_cents, dtype=np.float64) / 100.0,
                        _recover_cents(
                            person(
                                "medicaid_ltss_csra_resources_awaiting_transfer",
                                b_start,
                            )
                        ),
                    )
                    bs_await = np.minimum(np.maximum(bs_await_raw, 0.0), bs_csra)
                    bs_refusal = np.asarray(
                        person(
                            "medicaid_ltss_community_spouse_refusal_exception", b_start
                        ),
                        dtype=bool,
                    )
                    if np.any(bs_refusal) and bs_sim is not None:
                        bs_ref_v = bs_sim.tax_benefit_system.variables.get(
                            "medicaid_ltss_community_spouse_refusal_exception"
                        )
                        bs_ref_has_f = bs_ref_v is not None and (
                            bs_ref_v.get_formula(b_start) is not None
                            or getattr(bs_ref_v, "adds", None) is not None
                            or getattr(bs_ref_v, "subtracts", None) is not None
                        )
                        bs_ref_h = person.get_holder(
                            "medicaid_ltss_community_spouse_refusal_exception"
                        )
                        bs_ref_in = bs_ref_h is not None and (
                            b_start
                            in set(bs_ref_h.get_input_periods(branch_name=branch_name))
                        )
                        if not bs_ref_has_f and not bs_ref_in:
                            bs_refusal = np.zeros_like(bs_refusal, dtype=bool)
                    bs_own_ok = np.round(bs_own_res, 6) <= np.round(bs_res_lim, 6)
                    bs_init_ok = (
                        np.round(bs_own_res + bs_sp_res, 6)
                        <= np.round(bs_csra + bs_res_lim, 6)
                    ) | (bs_refusal & bs_own_ok)
                    bs_cont_ok = np.round(
                        np.maximum(bs_own_res - bs_await, 0.0), 6
                    ) <= np.round(bs_res_lim, 6)
                    bs_pre_1989 = np.asarray(
                        person(
                            "wi_medicaid_ltss_first_institutionalized_before_oct_1989",
                            b_start,
                        ),
                        dtype=bool,
                    )
                    bs_cs_ok = np.where(
                        bs_pre_1989,
                        bs_own_ok,
                        np.where(bs_init, bs_init_ok, bs_cont_ok),
                    )
                    start_assets_ok = np.where(bs_has_cs, bs_cs_ok, bs_own_ok)
                m_ci_list = []
                m_mnil_list = []
                m_incurred_list = []
                m_proj_list = []
                m_notified_list = []
                m_notified_amt_list = []
                m_notified_ci_list = []
                for rel in range(-s_off_i, wi_budget_months - s_off_i):
                    m_period = period.offset(rel, "month")
                    _, m_abd_ci, m_coc64, m_exp64, m_ssi_comps = _abd_mn_month_balance(
                        m_period,
                        in_budget_mask=in_grp,
                        budget_start_period=b_start,
                        return_components=True,
                    )
                    m_au_wi = person("medicaid_ltss_assistance_unit_size", m_period)
                    m_has_cs_wi = person("medicaid_ltss_has_community_spouse", m_period)
                    # WI MEH §§ 15.1.1 & 24.5: in a 2-person community EBD
                    # month (e.g. an elected pre-institutionalization month with
                    # assistance_unit_size == 2 and no community spouse),
                    # combine both spouses' post-exclusion SSI income components
                    # (preserving exempt interest/dividends, $60/$30 irregular,
                    # COLA, needs-based aid, student, IRWE, and BWE exclusions)
                    # under SSI couple budgeting (one $20 general disregard and
                    # one $65 + 1/2 earned disregard) unless
                    # medicaid_ltss_countable_income was explicitly overridden.
                    m_wi_2p_comm = (
                        in_grp
                        & (m_au_wi == 2)
                        & (~m_has_cs_wi)
                        & (person.marital_unit.nb_persons() >= 2)
                    )
                    if np.any(m_wi_2p_comm):
                        m_ov_2p = np.asarray(
                            person("medicaid_ltss_countable_income_override", m_period),
                            dtype=np.float64,
                        )
                        m_has_ov_2p = m_ov_2p >= 0.0
                        m_ci_mk_2p = np.asarray(
                            person(
                                "medicaid_ltss_countable_income_explicit_marker",
                                m_period,
                            ),
                            dtype=bool,
                        )
                        m_use_couple_2p = m_wi_2p_comm & (~m_has_ov_2p) & (~m_ci_mk_2p)
                        if np.any(m_use_couple_2p):
                            m_ssi_ex_2p = parameters(
                                m_period
                            ).gov.ssa.ssi.income.exclusions
                            (
                                m_comb_un_2p,
                                m_nb_bar_2p,
                                m_comb_ea_2p,
                                m_irwe_2p,
                                m_bwe_2p,
                            ) = m_ssi_comps
                            m_comb_nb_elig_2p = np.asarray(
                                person.marital_unit.sum(m_nb_bar_2p),
                                dtype=np.float64,
                            )
                            m_gen_elig_u_2p = np.maximum(
                                m_comb_un_2p - m_comb_nb_elig_2p, 0.0
                            )
                            m_gen_u_2p = np.minimum(
                                m_gen_elig_u_2p, float(m_ssi_ex_2p.general)
                            )
                            m_rem_gen_2p = np.maximum(
                                float(m_ssi_ex_2p.general) - m_gen_u_2p, 0.0
                            )
                            m_comb_irwe_2p = np.asarray(
                                person.marital_unit.sum(m_irwe_2p),
                                dtype=np.float64,
                            )
                            m_comb_bwe_2p = np.asarray(
                                person.marital_unit.sum(m_bwe_2p),
                                dtype=np.float64,
                            )
                            m_comb_ce_2p = np.maximum(
                                np.maximum(
                                    m_comb_ea_2p
                                    - m_rem_gen_2p
                                    - float(m_ssi_ex_2p.earned)
                                    - m_comb_irwe_2p,
                                    0.0,
                                )
                                * (1.0 - float(m_ssi_ex_2p.earned_share))
                                - m_comb_bwe_2p,
                                0.0,
                            )
                            m_couple_ci_2p = np.maximum(
                                m_comb_un_2p - m_gen_u_2p + m_comb_ce_2p, 0.0
                            )
                            m_abd_ci = np.where(
                                m_use_couple_2p, m_couple_ci_2p, m_abd_ci
                            )
                    m_wi_mn_p = parameters(
                        m_period
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial.wi.medically_needy
                    m_mnil = np.where(
                        (m_au_wi == 2) & ~m_has_cs_wi,
                        float(m_wi_mn_p.couple_income_level),
                        float(m_wi_mn_p.income_level),
                    )
                    m_is_hosp = np.asarray(
                        person("medicaid_ltss_is_hospital_inpatient", m_period),
                        dtype=bool,
                    )
                    m_setting = person("medicaid_ltss_setting", m_period)
                    # WI-19-0011 p. 30 & 42 CFR § 435.831(g)(1): projected care
                    # counts only for institutional NF/ICF-IID months (never
                    # acute hospital stays or explicitly non-institutional
                    # HCBS/NONE months).
                    m_proj = np.where(
                        (m_setting == settings.INSTITUTIONAL) & ~m_is_hosp,
                        m_coc64,
                        0.0,
                    )
                    m_ci_list.append(m_abd_ci)
                    m_mnil_list.append(m_mnil)
                    m_incurred_list.append(m_proj + m_exp64)
                    m_proj_list.append(m_proj)
                    m_notified_list.append(
                        np.asarray(
                            person(
                                "wi_medicaid_ltss_deductible_already_notified",
                                m_period,
                            ),
                            dtype=bool,
                        )
                    )
                    _notified_amt_raw = np.asarray(
                        person(
                            "wi_medicaid_ltss_notified_deductible_amount",
                            m_period,
                        ),
                        dtype=np.float64,
                    )
                    _notified_amt_res = np.asarray(
                        person(
                            "wi_medicaid_ltss_notified_deductible_amount_precision_residual",
                            m_period,
                        ),
                        dtype=np.float64,
                    )
                    m_notified_amt_list.append(
                        np.where(
                            _notified_amt_raw >= 0.0,
                            _notified_amt_raw + _notified_amt_res,
                            _notified_amt_raw,
                        )
                    )
                    _notified_ci_raw = np.asarray(
                        person(
                            "wi_medicaid_ltss_notified_monthly_countable_income",
                            m_period,
                        ),
                        dtype=np.float64,
                    )
                    _notified_ci_res = np.asarray(
                        person(
                            "wi_medicaid_ltss_notified_monthly_countable_income_precision_residual",
                            m_period,
                        ),
                        dtype=np.float64,
                    )
                    m_notified_ci_list.append(
                        np.where(
                            _notified_ci_raw >= 0.0,
                            _notified_ci_raw + _notified_ci_res,
                            _notified_ci_raw,
                        )
                    )
                # WI-25-0005 p. 90 & WI MEH § 24.6.1:
                # 1. Total allowable expenses at evaluation month s_off_i always
                #    include all incurred expenses through s_off_i plus
                #    qualifying projected institutional care in remaining months.
                # 2. The current recalculated deductible sums all 6 months'
                #    excess income (taking into account all changes known at
                #    creation and allowing income decreases to reduce the
                #    deductible).
                # 3. Once determined and notified in an earlier month k < s_off_i
                #    (or via explicit wi_medicaid_ltss_notified_deductible_amount),
                #    the deductible can NEVER increase for post-notification
                #    income increases — and later income decreases reduce the
                #    notified deductible without bringing disregarded post-notice
                #    increases back into the recalculation.
                eval_exp = np.zeros_like(cur_abd_mn_ci, dtype=np.float64)
                recalc_ded = np.zeros_like(cur_abd_mn_ci, dtype=np.float64)
                for j in range(wi_budget_months):
                    eval_exp = eval_exp + (
                        m_incurred_list[j] if j <= s_off_i else m_proj_list[j]
                    )
                    recalc_ded = recalc_ded + np.maximum(
                        m_ci_list[j] - m_mnil_list[j], 0.0
                    )
                eff_ded = recalc_ded.copy()
                for k_idx in range(s_off_i + 1):
                    n_amt_k = m_notified_amt_list[k_idx]
                    has_explicit_amt = n_amt_k >= 0.0
                    if k_idx < s_off_i:
                        notified_k = m_notified_list[k_idx] | has_explicit_amt
                        if np.any(in_grp & notified_k):
                            cap_ded_k = np.zeros_like(cur_abd_mn_ci, dtype=np.float64)
                            drop_after_k = np.zeros_like(
                                cur_abd_mn_ci, dtype=np.float64
                            )
                            ci_at_k = m_ci_list[k_idx]
                            # When an explicit revised notice amount `n_amt_k`
                            # exists (e.g. an October recalculation notice),
                            # verify whether either `m_notified_ci_list` or the
                            # flat-from-`k_idx` schedule reconciles to `n_amt_k`
                            # within half a cent (0.005). If neither matches
                            # (e.g. a non-flat revised notice already embedding
                            # lower future months), never invent a synthetic
                            # post-notice drop from `ci_at_k` (WI MEH § 24.6.1).
                            sched_sum_k = np.zeros_like(cur_abd_mn_ci, dtype=np.float64)
                            flat_sum_k = np.zeros_like(cur_abd_mn_ci, dtype=np.float64)
                            has_any_n_ci_k = np.zeros_like(cur_abd_mn_ci, dtype=bool)
                            for j in range(wi_budget_months):
                                n_ci_j = m_notified_ci_list[j]
                                has_any_n_ci_k = has_any_n_ci_k | (n_ci_j >= 0.0)
                                flat_ci_j = m_ci_list[j] if j <= k_idx else ci_at_k
                                sched_ci_j = np.where(n_ci_j >= 0.0, n_ci_j, flat_ci_j)
                                sched_sum_k = sched_sum_k + np.maximum(
                                    sched_ci_j - m_mnil_list[j], 0.0
                                )
                                flat_sum_k = flat_sum_k + np.maximum(
                                    flat_ci_j - m_mnil_list[j], 0.0
                                )
                            use_sched_for_k = (~has_explicit_amt) | (
                                has_any_n_ci_k
                                & (np.abs(sched_sum_k - n_amt_k) <= 0.005)
                            )
                            use_flat_for_k = (~has_explicit_amt) | (
                                (~use_sched_for_k)
                                & (np.abs(flat_sum_k - n_amt_k) <= 0.005)
                            )
                            apply_drop_k = use_sched_for_k | use_flat_for_k
                            for j in range(wi_budget_months):
                                n_ci_j = m_notified_ci_list[j]
                                base_ci_j = np.where(
                                    use_sched_for_k & (n_ci_j >= 0.0),
                                    n_ci_j,
                                    m_ci_list[j] if j <= k_idx else ci_at_k,
                                )
                                eff_ci_j = (
                                    np.minimum(m_ci_list[j], base_ci_j)
                                    if j > k_idx
                                    else m_ci_list[j]
                                )
                                cap_ded_k = cap_ded_k + np.maximum(
                                    eff_ci_j - m_mnil_list[j], 0.0
                                )
                                if j > k_idx:
                                    base_ex_j = np.maximum(
                                        base_ci_j - m_mnil_list[j], 0.0
                                    )
                                    act_ex_j = np.maximum(
                                        m_ci_list[j] - m_mnil_list[j], 0.0
                                    )
                                    drop_j = np.maximum(base_ex_j - act_ex_j, 0.0)
                                    drop_after_k = drop_after_k + np.where(
                                        apply_drop_k, drop_j, 0.0
                                    )
                            adj_n_amt_k = np.maximum(n_amt_k - drop_after_k, 0.0)
                            eff_cap_k = np.where(
                                has_explicit_amt, adj_n_amt_k, cap_ded_k
                            )
                            eff_ded = np.where(
                                notified_k, np.minimum(eff_ded, eff_cap_k), eff_ded
                            )
                    elif np.any(in_grp & has_explicit_amt):
                        eff_ded = np.where(
                            has_explicit_amt, np.minimum(eff_ded, n_amt_k), eff_ded
                        )
                ded_certified = np.round(eval_exp, 6) >= np.round(eff_ded, 6)
                grp_ok = start_assets_ok & ded_certified
                wi_ssi_method_ok = np.where(in_grp, grp_ok, wi_ssi_method_ok)
            wi_institutional_mn_eligible = wi_mn_active & wi_ssi_method_ok
        else:
            wi_institutional_mn_eligible = np.zeros_like(
                va_institutional_mn_eligible, dtype=bool
            )
        # Rhode Island (210-RICR-50-00-2 §§ 2.5-2.7, 210-RICR-50-00-6
        # § 6.4(C)(3), 210-RICR-40-00-3 §§ 3.2.8(A)(8), 3.4.3(A)(7), 3.4.4,
        # Current RI State Plan SPA RI-19-0002 p. 5, & 42 CFR § 435.831(g)):
        # requires (1) SSI-method countable income strictly > 300% SSI cap
        # (§ 2.5(B)(1)), (2) SSI-method countable income <= projected
        # institutional private-pay rate ceiling (§ 2.5(A); explicit
        # ri_medicaid_ltss_private_pay_rate if >= 0, else published nursing
        # facility private-pay ceiling $10,190/mo under § 2.7(A)), AND (3)
        # excess income absorbed by projected Medicaid-rate institutional care
        # (medicaid_ltss_cost_of_care per Approved State Plan p. 5 & 42 CFR
        # § 435.831(g)) plus incurred medical expenses leaves <= $1,200 MNIL.
        ri_pp_raw = _recover_cents(person("ri_medicaid_ltss_private_pay_rate", period))
        ri_fac_type = person("ri_medicaid_ltss_facility_type", period)
        ri_fac_vals = ri_fac_type.possible_values
        ri_default_pp_ceiling = select(
            [
                ri_fac_type == ri_fac_vals.ICF_IDD,
                ri_fac_type == ri_fac_vals.LONG_TERM_HOSPITAL,
            ],
            [
                float(p.ri.medically_needy.private_pay_icf_idd_rate),
                float(p.ri.medically_needy.private_pay_long_term_hospital_rate),
            ],
            default=float(p.ri.medically_needy.private_pay_nursing_facility_rate),
        )
        ri_private_pay_ceiling = np.where(
            ri_pp_raw >= 0, ri_pp_raw, ri_default_pp_ceiling
        )
        # 42 CFR § 435.831(g)(1): acute-care hospital stays are excluded from
        # projected institutional care deductions (only actually incurred
        # medical expenses in medicaid_ltss_medically_needy_expenses count).
        # 210-RICR-50-00-2 § 2.5(B)(3) & 210-RICR-50-00-8 § 8.6(A)(1)(a):
        # deduct Rhode Island's mandatory $75 personal needs allowance before
        # testing remaining excess income against the $1,200 MNIL.
        ri_proj_coc64 = np.where(
            person("medicaid_ltss_is_hospital_inpatient", period), 0.0, cur_coc64
        )
        ri_pna_std = float(p.ri.medically_needy.personal_needs_allowance)
        # 210-RICR-50-00-8 § 8.6(A)(1)(b): an already-reduced $90 VA
        # improved nursing-facility pension (38 U.S.C. § 5503(d), reported in
        # ri_medicaid_ltss_reduced_va_pension) replaces the standard $75
        # personal needs allowance rather than stacking on top of it, while
        # other federally excluded non-income (e.g. restitution reported in
        # medicaid_ltss_excluded_non_income) preserves the full $75 PNA.
        ri_va_reduced_pen = _recover_cents(
            max_(person("ri_medicaid_ltss_reduced_va_pension", period), 0)
        )
        ri_pna = np.where(
            ri_va_reduced_pen > 0.0,
            np.maximum(ri_pna_std - ri_va_reduced_pen, 0.0),
            ri_pna_std,
        )
        ri_balance = np.maximum(
            cur_abd_mn_ci - ri_pna - cur_mn_exp64 - ri_proj_coc64, 0.0
        )
        ri_sil64 = np.asarray(special_income_limit, dtype=np.float64)
        ri_institutional_mn_eligible = (
            (state == states.RI)
            & (setting == settings.INSTITUTIONAL)
            & (np.round(cur_abd_mn_ci, 6) > np.round(ri_sil64, 6))
            & (np.round(cur_abd_mn_ci, 6) <= np.round(ri_private_pay_ceiling, 6))
            & (
                np.round(ri_balance, 6)
                <= np.round(float(p.ri.medically_needy.income_level), 6)
            )
        )

        # Louisiana (LAC 50:III.2313, Approved SPA LA-23-0002 pp. 8-9, OMB
        # Bulletin 23-01, Manual H-1040, H-1041.4 & Z-300): one-month LTC
        # Spend-Down Medically Needy compares SSI-disregarded income less
        # medical expenses and monthly cost of care (converted at 30.4167
        # days/mo per LDH H-1041.4) against the single MNIES ($100 across all
        # 37 OMB MSA urban parishes; $92 across the remaining 27 rural
        # parishes). Guard parish lookup on LA institutional rows so other
        # states never trigger county CSV/Pandas work.
        la_mn_active = (state == states.LA) & (setting == settings.INSTITUTIONAL)
        if np.any(la_mn_active):
            la_region = person("la_medicaid_ltss_parish_region", period)
            la_regions = la_region.possible_values
            la_mnies = where(
                la_region == la_regions.URBAN,
                float(p.la.medically_needy.income_level.URBAN),
                float(p.la.medically_needy.income_level.RURAL),
            )
            la_institutional_mn_eligible = la_mn_active & (
                np.round(np.maximum(cur_month_balance, 0.0), 6) <= np.round(la_mnies, 6)
            )
        else:
            la_institutional_mn_eligible = np.zeros_like(
                ri_institutional_mn_eligible, dtype=bool
            )
        # West Virginia (WV IMM §§ 24.7.2.D, 24.7.2.D.1 & Ch. 4 App. A p. 239;
        # Approved WV State Plan WV-25-0003 p. 11; 42 CFR § 435.831(g)(1)):
        # one-month SSI-related institutional spenddown compares SSI-disregarded
        # income less incurred medical expenses and (for non-hospital NF/ICF-IID
        # stays only — acute-care hospital costs are never projected under 42 CFR
        # § 435.831(g)(1)) monthly Medicaid facility rate (30 days/mo per WV IMM
        # § 24.7.2.D.1) against the 1-person monthly MNIL ($200).
        wv_is_hosp = np.asarray(
            person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
        )
        wv_proj_coc64 = np.where(wv_is_hosp, 0.0, cur_coc64)
        wv_balance = np.where(
            wv_is_hosp,
            np.maximum(cur_abd_mn_ci - cur_mn_exp64, 0.0),
            np.maximum(cur_month_balance, 0.0),
        )
        wv_institutional_mn_eligible = (
            (state == states.WV)
            & (setting == settings.INSTITUTIONAL)
            & (
                np.round(wv_balance, 6)
                <= np.round(float(p.wv.medically_needy.income_level), 6)
            )
        )
        # Shared exact float64 MMMNA / CSMA helper for NC Step II Patient
        # Monthly Liability (10A NCAC 23E .0209-.0210; MA-2270 V.C), KS final
        # institutional client obligation (K.A.R. 129-6-54(d)(2)-(3); KEESM
        # § 8172.2), UT cost-of-care contribution (R414-304-11; § 463-1), MT
        # post-eligibility patient liability (ARM 37.82.1320), and ND recipient
        # liability (N.D. Admin. Code §§ 75-02-02.1-38.1, -40, -41).
        b11_liab_active = (
            (state == states.NC)
            | (state == states.KS)
            | (state == states.UT)
            | (state == states.MT)
            | (state == states.ND)
            | (state == states.MA)
            | (state == states.MN)
            | (state == states.MO)
            | (state == states.CA)
            | (state == states.NY)
        ) & (setting == settings.INSTITUTIONAL)
        b11_csma64 = np.zeros(person.count, dtype=np.float64)
        mt_csma64 = np.zeros(person.count, dtype=np.float64)
        ma_csma64 = np.zeros(person.count, dtype=np.float64)
        mn_csma64 = np.zeros(person.count, dtype=np.float64)
        mo_csma64 = np.zeros(person.count, dtype=np.float64)
        ca_csma64 = np.zeros(person.count, dtype=np.float64)
        ny_csma64 = np.zeros(person.count, dtype=np.float64)
        if np.any(b11_liab_active):
            b11_has_cs = np.asarray(
                person("medicaid_ltss_has_community_spouse", period), dtype=bool
            )
            if np.any(b11_liab_active & b11_has_cs):
                from policyengine_us.tools.ltss_mn_inputs import (
                    _is_reformed_in_tbs,
                    is_var_abolished,
                )

                b11_sim = getattr(person, "simulation", None)
                b11_tbs = b11_sim.tax_benefit_system if b11_sim is not None else None
                b11_mmmna_h = (
                    person.get_holder("medicaid_ltss_mmmna")
                    if b11_sim is not None
                    else None
                )
                b11_mmmna_direct = b11_mmmna_h is not None and period in (
                    set(b11_mmmna_h.get_input_periods(branch_name=branch_name))
                    & set(b11_mmmna_h.get_known_periods(branch_name=branch_name))
                )
                b11_mmmna_ref = (
                    _is_reformed_in_tbs(b11_tbs, "medicaid_ltss_mmmna", period)
                    if b11_tbs is not None
                    else False
                )
                b11_mmmna_abol = is_var_abolished(
                    parameters, period, "medicaid_ltss_mmmna"
                )
                b11_min_m = float(p.federal.mmmna.minimum)
                b11_sh_r = float(p.federal.mmmna.shelter_threshold_rate)
                b11_max_m = float(p.federal.mmmna.maximum)
                b11_sh64 = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_community_spouse_shelter_expenses", period
                        ),
                        0,
                    )
                )
                b11_flat_max_mmmna_st = (state == states.CA) | (state == states.NY)
                b11_mmmna64 = np.where(
                    b11_flat_max_mmmna_st,
                    b11_max_m,
                    np.minimum(
                        b11_min_m + np.maximum(b11_sh64 - b11_min_m * b11_sh_r, 0.0),
                        b11_max_m,
                    ),
                )
                b11_m_ov = person("medicaid_ltss_mmmna_override", period)
                b11_m_ov_res = person(
                    "medicaid_ltss_mmmna_override_precision_residual", period
                )
                b11_m_dir_res = person("medicaid_ltss_mmmna_precision_residual", period)
                if b11_mmmna_abol:
                    b11_mmmna64 = np.zeros_like(b11_mmmna64, dtype=np.float64)
                elif b11_mmmna_direct or b11_mmmna_ref:
                    b11_m32 = np.asarray(
                        person("medicaid_ltss_mmmna", period), dtype=np.float32
                    )
                    b11_res_ok = (
                        b11_mmmna_direct
                        & (b11_m_dir_res != 0)
                        & (
                            np.abs(np.asarray(b11_m_dir_res, dtype=np.float64))
                            <= 16.0 * np.spacing(np.abs(b11_m32)).astype(np.float64)
                        )
                    )
                    b11_mmmna64 = np.maximum(
                        np.where(
                            b11_res_ok,
                            _with_residual64(b11_m32, b11_m_dir_res),
                            _recover_cents(b11_m32),
                        ),
                        0.0,
                    )
                else:
                    b11_mmmna64 = np.where(
                        b11_m_ov >= 0,
                        np.maximum(_with_residual64(b11_m_ov, b11_m_ov_res), 0.0),
                        b11_mmmna64,
                    )
                # 42 U.S.C. § 1396r-5(d)(1)(B), NC DHHS MA-2270 VI.A.7 & VI.B.1
                # (pp. 12-13), and KDHE Medical KEESM § 8144.2: do NOT award a
                # Community Spouse Monthly Income Allowance unless BOTH
                # community-spouse income is verified (nonnegative sentinel >= 0)
                # AND the amount actually made available to the community spouse
                # is explicitly established (medicaid_ltss_income_made_available_to_spouse
                # >= 0; omitting it fails closed to $0).
                b11_cs_inc_raw = _recover_cents(
                    person("medicaid_ltss_community_spouse_countable_income", period)
                )
                b11_cs_inc_verified = b11_cs_inc_raw >= 0.0
                b11_csma_calc64 = np.where(
                    b11_has_cs & b11_cs_inc_verified,
                    np.maximum(b11_mmmna64 - b11_cs_inc_raw, 0.0),
                    0.0,
                )
                b11_made_avail = _recover_cents(
                    person("medicaid_ltss_income_made_available_to_spouse", period)
                )
                b11_csma64 = np.where(
                    b11_made_avail >= 0.0,
                    np.minimum(b11_csma_calc64, b11_made_avail),
                    0.0,
                )
                mt_court64 = _recover_cents(
                    max_(
                        person(
                            "mt_medicaid_ltss_court_ordered_spousal_support", period
                        ),
                        0,
                    )
                )
                mt_csma64 = np.where(
                    b11_has_cs & (b11_made_avail >= 0.0),
                    np.minimum(
                        np.maximum(b11_csma_calc64, mt_court64),
                        b11_made_avail,
                    ),
                    0.0,
                )
                ma_court64 = _recover_cents(
                    max_(
                        person(
                            "ma_medicaid_ltss_court_ordered_spousal_support", period
                        ),
                        0,
                    )
                )
                ma_csma64 = np.where(
                    b11_has_cs & ((b11_made_avail >= 0.0) | (ma_court64 > 0.0)),
                    np.maximum(
                        np.minimum(b11_csma_calc64, np.maximum(b11_made_avail, 0.0)),
                        ma_court64,
                    ),
                    0.0,
                )
                mn_court64 = _recover_cents(
                    max_(
                        person(
                            "mn_medicaid_ltss_court_ordered_spousal_support", period
                        ),
                        0,
                    )
                )
                mn_csma64 = np.where(
                    b11_has_cs & ((b11_made_avail >= 0.0) | (mn_court64 > 0.0)),
                    np.maximum(
                        np.minimum(b11_csma_calc64, np.maximum(b11_made_avail, 0.0)),
                        mn_court64,
                    ),
                    0.0,
                )
                mo_court64 = _recover_cents(
                    max_(
                        person(
                            "mo_medicaid_ltss_court_ordered_spousal_support", period
                        ),
                        0,
                    )
                )
                mo_csma64 = np.where(
                    b11_has_cs & ((b11_made_avail >= 0.0) | (mo_court64 > 0.0)),
                    np.maximum(
                        np.minimum(b11_csma_calc64, np.maximum(b11_made_avail, 0.0)),
                        mo_court64,
                    ),
                    0.0,
                )
                ca_court64 = _recover_cents(
                    max_(
                        person(
                            "ca_medicaid_ltss_court_ordered_spousal_support", period
                        ),
                        0,
                    )
                )
                ca_csma64 = np.where(
                    b11_has_cs & ((b11_made_avail >= 0.0) | (ca_court64 > 0.0)),
                    np.maximum(
                        np.minimum(b11_csma_calc64, np.maximum(b11_made_avail, 0.0)),
                        ca_court64,
                    ),
                    0.0,
                )
                ny_court64 = _recover_cents(
                    max_(
                        person(
                            "ny_medicaid_ltss_court_ordered_spousal_support", period
                        ),
                        0,
                    )
                )
                ny_csma64 = np.where(
                    b11_has_cs & ((b11_made_avail >= 0.0) | (ny_court64 > 0.0)),
                    np.maximum(
                        np.minimum(b11_csma_calc64, np.maximum(b11_made_avail, 0.0)),
                        ny_court64,
                    ),
                    0.0,
                )

        # North Carolina (10A NCAC 23E .0203, .0209-.0210; NC DHHS DHB-5008B p. 1,
        # MA-2252, MA-2270 V.B-V.C pp. 6-7, VIII p. 18, & XI.A pp. 30-31, Change
        # Notice 03-26; 42 U.S.C. §§ 1396a(m)(2)(C), 1396d(p)(2)(D); 42 CFR
        # § 435.831(g)(1)):
        # - Step I: Categorically needy MAABD-N (100% FPL: $1,305 Jan-Mar /
        #   $1,330 eff. Apr. 1, 2026) with Title II Social Security COLA
        #   disregard during Jan-Mar transition months (and continuing in April+
        #   for ongoing beneficiaries per Change Notice 03-26) applied before the
        #   $20 general disregard, OR medically needy MAABD-M need test
        #   (DHB-5008B Step I A-D: excess over $242 PLA MNIL offset by non-acute
        #   facility 31-day private-pay rate or Medicaid rate plus predictable
        #   medical expenses and unmet medical needs).
        # - Step II (10A NCAC 23E .0209-.0210; MA-2270 V.C pp. 6-8, VIII p. 18,
        #   XI.A p. 30): for help with institutional LTC cost of care, gross
        #   countable income minus combined PNA (basic $70 + court-ordered
        #   guardianship fees up to min(actual, 10% gross, $25) + verified
        #   non-discretionary mandatory withholdings + ICF/IID work-incentive
        #   allowance computed on wages net of mandatory withholding, all capped
        #   at $242 combined), verified/made-available CSMA, dependent family
        #   allowance, and Step II unmet medical needs
        #   (nc_medicaid_ltss_unmet_medical_needs; excluding Medicaid-covered
        #   Step I predictable charges) must be strictly less than the facility's
        #   Medicaid reimbursement rate (continuing acute-care hospital
        #   inpatients >30 days are assigned PML per MA-2270 p. 30 XI.A.4.a
        #   without projecting acute costs in Step I).
        nc_is_hosp_cur = np.asarray(
            person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
        )
        nc_priv_rate64 = np.where(
            nc_is_hosp_cur,
            0.0,
            _recover_cents(
                max_(person("nc_medicaid_ltss_private_pay_rate", period), 0)
            ),
        )
        nc_unmet_med64 = np.maximum(
            _with_residual64(
                person("nc_medicaid_ltss_unmet_medical_needs", period),
                person(
                    "nc_medicaid_ltss_unmet_medical_needs_precision_residual", period
                ),
            ),
            0.0,
        )
        nc_earned_wh64 = _recover_cents(
            max_(person("nc_medicaid_ltss_mandatory_withholdings", period), 0)
        )
        nc_unearned_wh64 = _recover_cents(
            max_(person("nc_medicaid_ltss_unearned_mandatory_withholdings", period), 0)
        )
        nc_mand_wh_total64 = nc_earned_wh64 + nc_unearned_wh64
        nc_step1_extra_rate64 = np.maximum(nc_priv_rate64 - wv_proj_coc64, 0.0)
        # DHB-5008B Step I.C.1.b: deduct verified non-discretionary mandatory
        # withholdings in Step I as well as Step II.
        nc_step1_balance = np.maximum(
            wv_balance - nc_step1_extra_rate64 - nc_unmet_med64 - nc_mand_wh_total64,
            0.0,
        )
        nc_step1_cat_ok = np.round(np.maximum(cur_b11_cn_ci, 0.0), 6) <= np.round(
            float(p.nc.medically_needy.categorically_needy_income_level), 6
        )
        nc_step1_ok = nc_step1_cat_ok | (
            np.round(nc_step1_balance, 6)
            <= np.round(float(p.nc.medically_needy.income_level), 6)
        )
        nc_pna64 = float(p.nc.medically_needy.personal_needs_allowance)
        nc_is_icf_iid = np.asarray(
            person("nc_medicaid_ltss_is_icf_iid", period), dtype=bool
        )
        nc_guard_raw64 = _recover_cents(
            max_(person("nc_medicaid_ltss_guardianship_fees", period), 0)
        )
        nc_guard_ded64 = np.minimum(
            nc_guard_raw64, np.minimum(0.10 * cur_wi_gross_ci, 25.0)
        )
        # MA-2270 V.C.3.d: only mandatory withholdings from earned wages reduce
        # ICF/IID gross wages to net wages for the tiered work-incentive table;
        # pension/retirement withholdings do not reduce earned wages.
        nc_icf_net_wages64 = np.maximum(cur_mn_earned64 - nc_earned_wh64, 0.0)
        nc_icf_work_inc64 = np.where(
            nc_is_icf_iid & (~cur_b11_ov_active) & (nc_icf_net_wages64 >= 1.0),
            np.where(
                nc_icf_net_wages64 < 101.0,
                np.minimum(nc_icf_net_wages64, 50.0),
                np.where(
                    nc_icf_net_wages64 < 201.0,
                    80.0,
                    np.where(nc_icf_net_wages64 < 301.0, 130.0, 212.0),
                ),
            ),
            0.0,
        )
        # MA-2270 V.C.3 pp. 6-7: combined total for all four PNA types (basic
        # $70 + guardianship fees + non-discretionary mandatory withholdings +
        # ICF/IID work incentive) cannot exceed the $242 individual PLA
        # medically needy maintenance level.
        nc_total_pna64 = np.minimum(
            nc_pna64 + nc_guard_ded64 + nc_mand_wh_total64 + nc_icf_work_inc64,
            float(p.nc.medically_needy.income_level),
        )
        nc_fam64 = _recover_cents(
            max_(person("nc_medicaid_ltss_family_allowance", period), 0)
        )
        nc_pml64 = np.maximum(
            cur_wi_gross_ci - nc_total_pna64 - b11_csma64 - nc_fam64 - nc_unmet_med64,
            0.0,
        )
        nc_coc_exp_cur = np.asarray(
            person("medicaid_ltss_cost_of_care_explicit_marker", period), dtype=bool
        ) | _has_active_calculation("medicaid_ltss_cost_of_care", period)
        nc_step2_coc64 = np.where(nc_is_hosp_cur, cur_coc64, wv_proj_coc64)
        nc_step2_ok = np.where(
            nc_coc_exp_cur | (~nc_step1_cat_ok),
            np.round(nc_pml64, 6) < np.round(nc_step2_coc64, 6),
            True,
        )
        nc_institutional_mn_eligible = (
            (state == states.NC)
            & (setting == settings.INSTITUTIONAL)
            & nc_step1_ok
            & nc_step2_ok
        )
        # Kansas (K.A.R. 129-6-54(d)(2)(A)-(B) & (d)(3), 129-6-103, 129-6-111;
        # Approved SPA KS-25-0019 pp. 2 & 46; 2025 KS ch. 117 § 85(m); 2026 KS
        # ch. 150 § 74(m); Medical KEESM §§ 8151, 8172.2; 42 CFR § 435.831(g)(1)):
        # over-cap (> 300% SSI) applicants undergo (1) 1-month preliminary
        # spenddown comparing SSI-disregarded income (excluding countable-resource
        # interest per SPA KS-25-0019 p. 46) less incurred expenses and non-acute
        # projected Medicaid-rate care against the effective 100% SSI FBR PIL
        # ($967 eff. Jul. 1, 2025; $994 in 2026; $1,029 in 2027), AND (2) final
        # institutional determination testing client obligation (gross countable
        # income minus K.A.R. 129-6-111 / KEESM § 8151 institutional earned
        # deductions [BWE $300 standard or verified actual for blind at any age;
        # IRWE $100 standard or verified actual for others; first $65; and 1/2
        # remainder], $62 institutional PNA, verified/made-available CSMA, and
        # dependent family allowance) <= allowable facility Medicaid-rate care +
        # incurred medical expenses.
        ks_stage1_ok = np.round(wv_balance, 6) <= np.round(
            float(p.ks.medically_needy.income_level), 6
        )
        ks_pna64 = float(p.ks.medically_needy.personal_needs_allowance)
        ks_fam64 = _recover_cents(
            max_(person("ks_medicaid_ltss_family_allowance", period), 0)
        )
        ks_is_blind = np.asarray(person("is_blind", period.this_year), dtype=bool)
        ks_raw_bwe64 = _recover_cents(
            max_(person("medicaid_ltss_blind_work_expenses", period), 0)
        )
        ks_raw_irwe64 = _recover_cents(
            max_(person("medicaid_ltss_impairment_related_work_expenses", period), 0)
        )
        ks_bwe_std64 = float(p.ks.medically_needy.blind_work_expense_standard)
        ks_irwe_std64 = float(
            p.ks.medically_needy.impairment_related_work_expense_standard
        )
        ks_inst_we64 = np.where(
            ks_is_blind,
            np.where(ks_raw_bwe64 > 0.0, np.maximum(ks_raw_bwe64, ks_bwe_std64), 0.0),
            np.where(
                ks_raw_irwe64 > 0.0, np.maximum(ks_raw_irwe64, ks_irwe_std64), 0.0
            ),
        )
        ks_earned_we64 = np.minimum(ks_inst_we64, cur_mn_earned64)
        ks_countable_earned64 = 0.5 * np.maximum(
            cur_mn_earned64 - ks_earned_we64 - 65.0, 0.0
        )
        ks_earned_ded64 = np.where(
            ~cur_b11_ov_active,
            np.maximum(cur_mn_earned64 - ks_countable_earned64, 0.0),
            0.0,
        )
        # KDHE § 8150: Stage 2 patient liability uses gross countable income
        # INCLUDING countable-resource interest/dividends (which are excluded
        # only in Stage 1 preliminary spenddown per SPA KS-25-0019 p. 46).
        # KDHE § 8112.3(3): ordinary general-hospital stays (not temporary
        # bed-hold hospitalizations from an NF or ICF/IID) use Stage 1
        # medically needy spenddown without establishing facility patient
        # liability.
        ks_stage2_gross_ci64 = cur_wi_gross_ci + np.where(
            ~cur_b11_ov_active, cur_b11_int_div64, 0.0
        )
        ks_client_obligation64 = np.maximum(
            ks_stage2_gross_ci64 - ks_earned_ded64 - ks_pna64 - b11_csma64 - ks_fam64,
            0.0,
        )
        _ks_tbs_vars = (
            person.simulation.tax_benefit_system.variables
            if getattr(person, "simulation", None) is not None
            else {}
        )
        ks_is_temp_hosp_from_ltss = (
            np.asarray(
                person(
                    "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
                    period,
                ),
                dtype=bool,
            )
            if "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility"
            in _ks_tbs_vars
            else np.zeros(person.count, dtype=bool)
        ) | (
            np.asarray(
                person(
                    "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
                    period,
                ),
                dtype=bool,
            )
            if "medicaid_ltss_is_temporary_hospitalization_from_icf_iid" in _ks_tbs_vars
            else np.zeros(person.count, dtype=bool)
        )
        ks_is_general_hosp = nc_is_hosp_cur & (~ks_is_temp_hosp_from_ltss)
        ks_stage2_ok = np.where(
            ks_is_general_hosp,
            True,
            np.round(ks_client_obligation64, 6)
            <= np.round(wv_proj_coc64 + cur_mn_exp64, 6),
        )
        ks_institutional_mn_eligible = (
            (state == states.KS)
            & (setting == settings.INSTITUTIONAL)
            & ks_stage1_ok
            & ks_stage2_ok
        )
        # Nebraska (477 NAC ch. 22 § 005.03(B), ch. 25 §§ 002-003; Approved
        # SPA NE-19-0005 p. 56; NE DHHS 477-000-012; 42 U.S.C. §§ 1396a(m)(2)(C),
        # 1396d(p)(2)(D)(ii); 42 CFR § 435.831(g)(1)):
        # pure medically needy / ABD categorical state with no 300% cap.
        # Eligible categorically if SSI-method net income (with SSI student
        # earned-income exclusion, $85 + 1/2 earned disregard for blind /
        # blind-aged, BWE, statutory Jan-Feb Title II COLA disregard excluded
        # before the $20 general disregard, and qualifying private health
        # insurance premiums via ne_medicaid_ltss_private_health_insurance_premiums)
        # <= ABD/OMB 100% FPL ($1,330), OR medically needy Share of Cost (1-month
        # budget) if excess over MNIL ($392) is offset by non-acute projected
        # institutional care + incurred medical expenses + private health
        # insurance premiums.
        ne_priv_prem64 = _recover_cents(
            max_(
                person("ne_medicaid_ltss_private_health_insurance_premiums", period),
                0,
            )
        )
        ne_institutional_mn_eligible = (
            (state == states.NE)
            & (setting == settings.INSTITUTIONAL)
            & (
                (
                    np.round(np.maximum(cur_b11_cn_ci - ne_priv_prem64, 0.0), 6)
                    <= np.round(
                        float(p.ne.medically_needy.categorically_needy_income_level), 6
                    )
                )
                | (
                    np.round(np.maximum(wv_balance - ne_priv_prem64, 0.0), 6)
                    <= np.round(float(p.ne.medically_needy.income_level), 6)
                )
            )
        )
        # Utah (Utah Admin. Code R414-304-11(11)-(15); Utah DHHS Medicaid
        # Policy Manual §§ 431-4, 463-1(A)-(C), Table II-A): pure institutional
        # cost-of-care contribution state with no 300% cap and no $20 general
        # disregard. Deducts min(earned, $125), PNA ($45 long-term, or $382
        # 1-person BMS for single/no-community-spouse short-term return-home
        # stays <= 6 months), verified/made-available CSMA, dependent family
        # allowance, and health insurance premiums / incurred medical expenses.
        # Candidate: us-ut:medicaid-ltss-cost-of-care-equality
        # Under R414-304-11(15) and Manual § 463-1(C)(2), a contribution equal
        # to or less than the facility private-pay rate (falling back to
        # non-acute cost_of_care) is eligible, governing over § 463(A)(1)'s
        # summary phrasing ("must be less than").
        ut_has_cs = np.asarray(
            person("medicaid_ltss_has_community_spouse", period), dtype=bool
        )
        ut_short_term = np.asarray(
            person("ut_medicaid_ltss_is_short_term_return_home", period), dtype=bool
        )
        ut_earned_ded64 = np.where(
            ~cur_b11_ov_active,
            np.minimum(
                cur_mn_earned64,
                float(p.ut.medically_needy.earned_income_deduction),
            ),
            0.0,
        )
        ut_pna64 = np.where(
            ut_short_term & (~ut_has_cs),
            float(p.ut.medically_needy.short_term_bms),
            float(p.ut.medically_needy.personal_needs_allowance),
        )
        ut_fam64 = _recover_cents(
            max_(person("ut_medicaid_ltss_family_allowance", period), 0)
        )
        ut_contribution64 = np.maximum(
            cur_wi_gross_ci
            - ut_earned_ded64
            - ut_pna64
            - b11_csma64
            - ut_fam64
            - cur_mn_exp64,
            0.0,
        )
        ut_pp_raw = _recover_cents(person("ut_medicaid_ltss_private_pay_rate", period))
        ut_care_cap64 = np.where(
            ut_pp_raw >= 0.0,
            np.where(wv_is_hosp, 0.0, ut_pp_raw),
            wv_proj_coc64,
        )
        ut_institutional_mn_eligible = (
            (state == states.UT)
            & (setting == settings.INSTITUTIONAL)
            & (np.round(ut_contribution64, 6) <= np.round(ut_care_cap64, 6))
        )
        # Montana (ARM 37.82.1313, 37.82.1320(2),(4),(6)-(9); Montana DPHHS
        # ABD 013 & CMA 002): pure institutional CN/MN + post-eligibility
        # patient-liability state with no 300% cap and no $391 community
        # deduction for institutional applicants. Step 1 passes outright when
        # SSI-method net income <= $525 MNIL (encompassing $30 CN standard);
        # otherwise Step 2 patient liability (gross countable income minus
        # min(earned, $65), $50 PNA, single-only $525 home maintenance when
        # eligible OR married CSMA with court-ordered floor & dependent family
        # allowance, and incurred medical expenses) must be <= non-acute cost
        # of care.
        mt_step1_ok = np.round(cur_abd_mn_ci, 6) <= np.round(
            max(
                float(p.mt.medically_needy.categorically_needy_income_level),
                float(p.mt.medically_needy.income_level),
            ),
            6,
        )
        mt_earned_ded64 = np.where(
            ~cur_b11_ov_active,
            np.minimum(
                cur_mn_earned64,
                float(p.mt.medically_needy.earned_income_deduction),
            ),
            0.0,
        )
        mt_pna64 = float(p.mt.medically_needy.personal_needs_allowance)
        mt_hma_elig = np.asarray(
            person("mt_medicaid_ltss_home_maintenance_allowance_eligible", period),
            dtype=bool,
        )
        mt_hma64 = np.where(
            (~ut_has_cs) & mt_hma_elig,
            float(p.mt.medically_needy.income_level),
            0.0,
        )
        mt_fam64 = np.where(
            ut_has_cs,
            _recover_cents(
                max_(person("mt_medicaid_ltss_family_allowance", period), 0)
            ),
            0.0,
        )
        mt_patient_liability64 = np.maximum(
            cur_wi_gross_ci
            - mt_earned_ded64
            - mt_pna64
            - mt_hma64
            - mt_csma64
            - mt_fam64
            - cur_mn_exp64,
            0.0,
        )
        mt_institutional_mn_eligible = (
            (state == states.MT)
            & (setting == settings.INSTITUTIONAL)
            & (
                mt_step1_ok
                | (np.round(mt_patient_liability64, 6) <= np.round(wv_proj_coc64, 6))
            )
        )
        # North Dakota (N.D.C.C. § 50-24.1-02.6(6); 2025 HB 1485 § 2; N.D.
        # Admin. Code §§ 75-02-02.1-38.1, -40, -41, -41.1; ND HHS Manual
        # §§ 510-05-85-25, -85-40, -85-45): 209(b) pure institutional recipient
        # liability state with no 300% cap. Disregards statutory non-income
        # (including reduced $90 VA pension), liquid-asset interest/dividends,
        # and mandatory FICA/Medicare payroll taxes (7.65% default or explicit
        # deduction). Deducts nursing care income level / PNA ($118 eff.
        # July 2026 / $115 prior; ICF-ID $153/$149; short-term < 6 mo single
        # 90% FPL MNIL $1,197 eff. Apr. 2026 / $1,174 prior), verified/made-
        # available CSMA, dependent family allowance, health/LTCI premiums and
        # incurred medical expenses, and guardian/conservator fees up to 5% of
        # countable gross monthly income. Up to $15/mo of prior unpaid medical
        # expenses subtracts ONLY from non-medical-payment recipient liability
        # BEFORE adding LTCI benefit payments and VA Aid & Attendance
        # (510-05-85-25). Eligible iff remaining recipient liability <= $0 OR
        # strictly < non-acute cost of care (§ 75-02-02.1-41.1(2)).
        # Candidate: us-nd:medicaid-ltss-pna-manual-stale
        # Statutory HB 1485 § 2 + Manual 510-05-85-40 (Rev. 7/1/2026) $118 PNA
        # ($115 Jan-Jun 2026) governs over stale $100 text in Manual 510-05-85-45.
        nd_fica_ov = _recover_cents(
            person("nd_medicaid_ltss_mandatory_fica_medicare_deduction", period)
        )
        nd_fica64 = np.where(
            ~cur_b11_ov_active,
            np.where(
                nd_fica_ov >= 0.0,
                np.minimum(nd_fica_ov, cur_mn_earned64),
                cur_mn_earned64 * float(p.nd.medically_needy.fica_medicare_rate),
            ),
            0.0,
        )
        nd_short_term = np.asarray(
            person("nd_medicaid_ltss_is_short_term_return_home", period), dtype=bool
        )
        nd_is_icf_iid = np.asarray(
            person("nd_medicaid_ltss_is_icf_iid", period), dtype=bool
        )
        nd_pna64 = np.where(
            nd_short_term & (~ut_has_cs),
            float(p.nd.medically_needy.income_level),
            np.where(
                nd_is_icf_iid,
                float(p.nd.medically_needy.icf_iid_personal_needs_allowance),
                float(p.nd.medically_needy.personal_needs_allowance),
            ),
        )
        nd_fam64 = _recover_cents(
            max_(person("nd_medicaid_ltss_family_allowance", period), 0)
        )
        nd_guard_raw64 = _recover_cents(
            max_(person("nd_medicaid_ltss_guardian_conservator_fees", period), 0)
        )
        nd_guard64 = np.minimum(
            nd_guard_raw64,
            float(p.nd.medically_needy.guardian_fee_rate) * cur_wi_gross_ci,
        )
        nd_non_med_liab64 = np.maximum(
            cur_wi_gross_ci
            - nd_fica64
            - nd_pna64
            - b11_csma64
            - nd_fam64
            - cur_mn_exp64
            - nd_guard64,
            0.0,
        )
        nd_prior_med64 = np.minimum(
            _recover_cents(
                max_(
                    person("nd_medicaid_ltss_prior_unpaid_medical_expenses", period), 0
                )
            ),
            float(p.nd.medically_needy.prior_unpaid_medical_cap),
        )
        nd_ltci64 = _recover_cents(
            max_(person("medicaid_ltss_long_term_care_insurance_income", period), 0)
        )
        nd_va_aa64 = np.where(
            ~cur_b11_ov_active,
            _recover_cents(
                max_(person("medicaid_ltss_va_aid_and_attendance_income", period), 0)
            ),
            0.0,
        )
        nd_remaining_liab64 = (
            np.maximum(nd_non_med_liab64 - nd_prior_med64, 0.0) + nd_ltci64 + nd_va_aa64
        )
        nd_institutional_mn_eligible = (
            (state == states.ND)
            & (setting == settings.INSTITUTIONAL)
            & (
                (np.round(nd_remaining_liab64, 6) <= 0.0)
                | (np.round(nd_remaining_liab64, 6) < np.round(wv_proj_coc64, 6))
            )
        )
        # Massachusetts (130 CMR 519.006(A)(3), 520.025, 520.026(A)-(E),
        # 520.028(C), 520.030, 520.032): pure institutional Patient-Paid Amount
        # (PPA) & 6-month deductible screen with no 300% cap. Deducts $72.80
        # PNA, verified/made-available SMNA (with court-ordered floor),
        # family-maintenance-needs allowance, 6-month 100% FPL home-maintenance
        # allowance (single/no CS certified return within 6 months), and
        # health-insurance premiums / uncovered medical & guardianship expenses.
        # Eligible iff PPA <= non-acute public rate OR 6-month allowable bills
        # >= 6 * max(countable_gross - $72.80, 0).
        # 130 CMR 520.014(A) & IRS Publication 15: deduct qualifying mandatory
        # salary withholdings (defaulting to statutory employee FICA up to the
        # annual OASDI wage base, not 1/12 of the annual cap) and exclude
        # tagged SSI (130 CMR 520.015(A)) BEFORE the $11 work-related expense
        # deduction and $72.80 PNA.
        ma_pna64 = float(p.ma.medically_needy.personal_needs_allowance)
        ma_wh_raw = person("ma_medicaid_ltss_qualifying_salary_withholdings", period)
        ma_wh_in64 = np.where(
            np.asarray(ma_wh_raw, dtype=np.float64) >= 0.0,
            _recover_cents(ma_wh_raw),
            -1.0,
        )
        p_fica_ma = parameters(period).gov.irs.payroll
        ma_ss_cap_ann = float(p_fica_ma.social_security.cap)
        ma_ytd_prior_earned64 = np.zeros(person.count, dtype=np.float64)
        if period.start.month > 1 and np.any(
            (state == states.MA)
            & (~cur_b11_ov_active)
            & (ma_wh_in64 < 0.0)
            & (cur_mn_earned64 > 0.0)
        ):
            for _pm_ma in range(1, period.start.month):
                _prev_p_ma = period.offset(_pm_ma - period.start.month, "month")
                _prev_e_ma, _ = compute_medicaid_ltss_gross_earned_effective64(
                    person, _prev_p_ma, parameters, branch_name=branch_name
                )
                ma_ytd_prior_earned64 = ma_ytd_prior_earned64 + np.maximum(
                    _prev_e_ma, 0.0
                )
        ma_ss_cap_rem = np.maximum(ma_ss_cap_ann - ma_ytd_prior_earned64, 0.0)
        ma_default_fica64 = np.minimum(cur_mn_earned64, ma_ss_cap_rem) * float(
            p_fica_ma.social_security.rate.employee
        ) + cur_mn_earned64 * float(p_fica_ma.medicare.rate.employee)
        ma_withhold64 = np.where(
            ~cur_b11_ov_active,
            np.where(
                ma_wh_in64 >= 0.0,
                np.minimum(ma_wh_in64, cur_mn_earned64),
                ma_default_fica64,
            ),
            0.0,
        )
        ma_earned_after_wh64 = np.maximum(cur_mn_earned64 - ma_withhold64, 0.0)
        ma_earned_ded64 = np.where(
            ~cur_b11_ov_active,
            np.minimum(
                ma_earned_after_wh64,
                float(p.ma.medically_needy.earned_income_deduction),
            ),
            0.0,
        )
        ma_ssi_excl64 = np.where(
            ~cur_b11_ov_active,
            np.minimum(
                _recover_cents(max_(person("medicaid_ltss_ssi_income", period), 0)),
                cur_wi_gross_ci,
            ),
            0.0,
        )
        ma_countable_net64 = np.maximum(
            cur_wi_gross_ci - ma_ssi_excl64 - ma_withhold64 - ma_earned_ded64, 0.0
        )
        ma_short_term = np.asarray(
            person("ma_medicaid_ltss_is_short_term_return_home", period), dtype=bool
        )
        ma_hma64 = np.where(
            ma_short_term & (~ut_has_cs),
            float(p.ma.medically_needy.home_maintenance_allowance),
            0.0,
        )
        ma_fam64 = _recover_cents(
            max_(person("ma_medicaid_ltss_family_allowance", period), 0)
        )
        ma_ppa64 = np.maximum(
            ma_countable_net64
            - ma_pna64
            - ma_csma64
            - ma_fam64
            - ma_hma64
            - cur_mn_exp64,
            0.0,
        )
        ma_ded_mos = float(p.ma.medically_needy.deductible_months)
        # 130 CMR 520.030: 6-month deductible starts from countable income
        # (after 130 CMR 520.014(A) qualifying salary withholdings and $11
        # earned deduction) less the $72.80 PNA (before health insurance
        # premiums or spousal/family deductions).
        ma_6mo_ded64 = ma_ded_mos * np.maximum(ma_countable_net64 - ma_pna64, 0.0)
        ma_ded_bills32 = max_(
            person("ma_medicaid_ltss_six_month_deductible_bills", period), 0
        )
        ma_ded_bills_res = person(
            "ma_medicaid_ltss_six_month_deductible_bills_precision_residual", period
        )
        ma_ded_bills64 = np.where(
            ma_ded_bills_res != 0,
            np.maximum(
                np.asarray(ma_ded_bills32, dtype=np.float32).astype(np.float64)
                + np.asarray(ma_ded_bills_res, dtype=np.float32).astype(np.float64),
                0.0,
            ),
            _recover_cents(ma_ded_bills32),
        )
        ma_institutional_mn_eligible = (
            (state == states.MA)
            & (setting == settings.INSTITUTIONAL)
            & (
                (np.round(ma_ppa64, 6) <= np.round(wv_proj_coc64, 6))
                | (
                    (ma_ded_bills64 > 0.0)
                    & (np.round(ma_ded_bills64, 6) >= np.round(ma_6mo_ded64, 6))
                )
            )
        )
        # Minnesota (Minn. Stat. §§ 256B.056 subd. 4(f), 256B.0575 subd. 1(a)-(b),
        # 256B.058, 256B.35, 256B.36; MN DHS EPM §§ 2.4.2.5, 2.4.2.5.1 &
        # Appendix F): pure institutional LTC income-contribution screen with no
        # 300% cap. Counts VA Aid & Attendance and ordinary bank interest;
        # deducts tagged SSI (Minn. Stat. § 256B.35 / EPM § 2.4.2.5.1),
        # qualifying garnished child support / divorce maintenance, CPI-indexed
        # PNA ($132 in 2026 / $128 in 2025) OR single/same-day-couple <=3-month
        # 100% FPG home maintenance allowance ($1,330 eff. Jul 2026 / $1,305
        # prior, inclusive of PNA and allocated to the most advantageous spouse
        # per marital unit under Minn. Stat. § 256B.0575 & EPM § 2.4.2.5.1),
        # special disabled work allowance ($80 + work expenses capped at earned
        # income ONLY for SSA/SMRT-certified disabled residents under an
        # individual plan of rehabilitation per § 256B.36 & EPM § 2.4.2.5.1),
        # guardian/conservator fees up to min(5% of gross, $100), verified/
        # made-available CSMA (with court-ordered floor), family allocation, and
        # health premiums / medical expenses. Per EPM § 2.4.2.5, for an
        # applicant without a community spouse, the admission and discharge
        # months use the community MA-ABD income test (100% FPG or 81% FPG
        # community MNIL spenddown) rather than the LTC contribution calculation.
        mn_pna64 = float(p.mn.medically_needy.personal_needs_allowance)
        mn_is_disabled = np.zeros(person.count, dtype=bool)
        if np.any(state == states.MN):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_financial_pathway import (
                ssdi_active_in_period,
            )

            mn_ssi_dis_explicit = np.asarray(
                person(
                    "medicaid_ltss_is_ssi_disabled_explicit_marker", period.this_year
                ),
                dtype=bool,
            )
            mn_is_disabled = (
                np.asarray(
                    person(
                        "mn_medicaid_ltss_has_ssa_or_smrt_disability_certification",
                        period,
                    ),
                    dtype=bool,
                )
                | (
                    mn_ssi_dis_explicit
                    & np.asarray(
                        person("is_ssi_disabled", period.this_year), dtype=bool
                    )
                )
                | ssdi_active_in_period(person, period)
            )
        mn_has_irp = np.asarray(
            person("mn_medicaid_ltss_has_rehabilitation_plan", period), dtype=bool
        )
        mn_work_exp64 = _recover_cents(
            max_(person("mn_medicaid_ltss_work_related_expenses", period), 0)
        )
        mn_work_allow64 = np.where(
            (~cur_b11_ov_active)
            & mn_is_disabled
            & mn_has_irp
            & (cur_mn_earned64 > 0.0),
            np.minimum(
                cur_mn_earned64,
                float(p.mn.medically_needy.disabled_work_allowance) + mn_work_exp64,
            ),
            0.0,
        )
        mn_ssi_excl64 = np.where(
            ~cur_b11_ov_active,
            np.minimum(
                _recover_cents(max_(person("medicaid_ltss_ssi_income", period), 0)),
                cur_wi_gross_ci,
            ),
            0.0,
        )
        # Minn. Stat. § 256B.35, subd. 1(c)-(d): court-ordered spousal
        # maintenance garnishment (and collection fees) is uncapped, while
        # child-support garnishment is capped at $250/month and applies only
        # to the extent not already deducted as a monthly child allowance
        # under § 256B.0575, subd. 1(a)(5).
        mn_garnished_maint64 = _recover_cents(
            max_(
                person("mn_medicaid_ltss_garnished_spousal_maintenance", period),
                0,
            )
        )
        mn_garnished_cs_raw64 = _recover_cents(
            max_(person("mn_medicaid_ltss_garnished_child_support", period), 0)
        )
        mn_garnished_cs_ov64 = _recover_cents(
            max_(
                person(
                    "mn_medicaid_ltss_garnished_child_support_family_allowance_overlap",
                    period,
                ),
                0,
            )
        )
        mn_garnished_cs64 = np.minimum(
            np.maximum(mn_garnished_cs_raw64 - mn_garnished_cs_ov64, 0.0),
            float(p.mn.medically_needy.garnished_child_support_cap),
        )
        mn_garnished64 = mn_garnished_maint64 + mn_garnished_cs64
        mn_guard_raw64 = _recover_cents(
            max_(person("mn_medicaid_ltss_guardian_conservator_fees", period), 0)
        )
        mn_guard64 = np.minimum(
            mn_guard_raw64,
            np.minimum(
                float(p.mn.medically_needy.guardian_fee_rate) * cur_wi_gross_ci,
                float(p.mn.medically_needy.guardian_fee_cap),
            ),
        )
        mn_fam64 = _recover_cents(
            max_(person("mn_medicaid_ltss_family_allowance", period), 0)
        )
        mn_non_pers_ded64 = (
            mn_ssi_excl64
            + mn_work_allow64
            + mn_guard64
            + mn_csma64
            + mn_fam64
            + mn_garnished64
            + cur_mn_exp64
        )
        mn_is_admit_or_discharge = (
            np.asarray(
                person("medicaid_ltss_is_month_of_institutional_admission", period),
                dtype=bool,
            )
            | np.asarray(
                person("mn_medicaid_ltss_is_month_of_institutional_discharge", period),
                dtype=bool,
            )
        ) & (~ut_has_cs)
        mn_hma_amt = float(p.mn.medically_needy.home_maintenance_allowance)
        mn_short_term = np.asarray(
            person("mn_medicaid_ltss_is_short_term_return_home", period), dtype=bool
        )
        mn_short_term_eff = (
            mn_short_term
            & (~ut_has_cs)
            & (pathway != pathways.UNMODELED)
            & (setting == settings.INSTITUTIONAL)
            & (~mn_is_admit_or_discharge)
        ).copy()
        is_mn_st_mask = np.asarray(state == states.MN, dtype=bool)
        if np.any(mn_short_term_eff & is_mn_st_mask):
            mu_ids_mn = np.asarray(person.marital_unit.members_entity_id)
            mu_groups_mn = {}
            for idx_mn in range(person.count):
                if mn_short_term_eff[idx_mn] and is_mn_st_mask[idx_mn]:
                    mu_groups_mn.setdefault(int(mu_ids_mn[idx_mn]), []).append(idx_mn)
            for members_mn in mu_groups_mn.values():
                if len(members_mn) <= 1:
                    continue
                best_idx = members_mn[0]
                best_score = (-1, -1.0)
                for cand_i in members_mn:
                    elig_cnt = 0
                    cand_red = 0.0
                    for j in members_mn:
                        no_hma_c = max(
                            float(cur_wi_gross_ci[j] - mn_pna64 - mn_non_pers_ded64[j]),
                            0.0,
                        )
                        if j == cand_i:
                            with_hma_c = max(
                                float(
                                    cur_wi_gross_ci[j]
                                    - max(mn_pna64, mn_hma_amt)
                                    - mn_non_pers_ded64[j]
                                ),
                                0.0,
                            )
                            if round(with_hma_c, 6) <= round(
                                float(wv_proj_coc64[j]), 6
                            ):
                                elig_cnt += 1
                            cand_red = no_hma_c - with_hma_c
                        else:
                            if round(no_hma_c, 6) <= round(float(wv_proj_coc64[j]), 6):
                                elig_cnt += 1
                    score = (elig_cnt, round(cand_red, 6))
                    if score > best_score:
                        best_score = score
                        best_idx = cand_i
                for j in members_mn:
                    mn_short_term_eff[j] = j == best_idx
        mn_hma64 = np.where(mn_short_term_eff, mn_hma_amt, 0.0)
        # Minn. Stat. § 256B.0575, subd. 1(a)(1) & (b): deduct BOTH the
        # personal needs allowance under § 256B.35 and the paragraph (b)
        # home maintenance allocation (statute-first over MN EPM § 2.4.2.5.1's
        # combined HMA replacing PNA; see
        # us-mn:medicaid-ltss-home-maintenance-allowance-stacking).
        mn_personal_alloc64 = mn_pna64 + mn_hma64
        mn_spenddown64 = np.maximum(
            cur_wi_gross_ci - mn_personal_alloc64 - mn_non_pers_ded64,
            0.0,
        )
        # Minn. Stat. § 256B.056, subd. 5c(b)(2) (via subd. 4(a)), subd. 1b, &
        # MN EPM § 2.3.3.3.2.2: community MA-ABD income and spenddown standard
        # is 100% FPG (already incorporating the $20 general disregard, so no
        # separate $20 disregard is taken). From January 1 through June 30,
        # the current-year RSDI COLA increase is disregarded in community
        # MA-ABD income calculations (never July-Dec or in LTC calculations).
        mn_comm_fpg100 = float(p.mn.medically_needy.community_mnil)
        mn_rsdi_cola64 = (
            np.where(
                ~cur_b11_ov_active,
                _recover_cents(
                    max_(person("mn_medicaid_ltss_rsdi_cola_disregard", period), 0)
                ),
                0.0,
            )
            if period.start.month <= 6
            else np.zeros(person.count, dtype=np.float64)
        )
        # Compute MN community countable income without the extra $20 general
        # disregard, enforcing SSI claimant qualification on IRWE and BWE
        # (20 CFR § 416.1112(c)(6),(8); MN EPM § 2.3.3.3.2.2).
        mn_comm_unearned64 = np.maximum(
            cur_wi_gross_ci - cur_mn_earned64 - mn_ssi_excl64 - mn_rsdi_cola64,
            0.0,
        )
        mn_comm_irwe64 = _recover_cents(
            max_(
                person(
                    "medicaid_ltss_excluded_impairment_related_work_expenses", period
                ),
                0,
            )
        )
        mn_comm_month_age, _ = compute_ltss_month_age(
            person, period, branch_name=branch_name
        )
        mn_comm_aged_thr = float(
            parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        )
        mn_comm_bwe_elig = np.asarray(
            person("is_blind", period.this_year), dtype=bool
        ) & (
            (mn_comm_month_age < mn_comm_aged_thr)
            | np.asarray(
                person("medicaid_ltss_received_blind_payments_before_age_65", period),
                dtype=bool,
            )
        )
        mn_comm_bwe64 = np.where(
            mn_comm_bwe_elig,
            _recover_cents(
                max_(person("medicaid_ltss_blind_work_expenses", period), 0)
            ),
            0.0,
        )
        mn_comm_earned_net64 = np.maximum(
            0.5 * np.maximum(cur_mn_earned64 - 65.0 - mn_comm_irwe64, 0.0)
            - mn_comm_bwe64,
            0.0,
        )
        mn_comm_net64 = np.where(
            cur_b11_ov_active,
            np.maximum(cur_wi_gross_ci, 0.0),
            mn_comm_unearned64 + mn_comm_earned_net64,
        )
        mn_comm_eligible = (
            np.round(mn_comm_net64, 6) <= np.round(mn_comm_fpg100, 6)
        ) | (
            np.round(np.maximum(mn_comm_net64 - mn_comm_fpg100, 0.0), 6)
            <= np.round(wv_proj_coc64 + cur_mn_exp64, 6)
        )
        mn_institutional_mn_eligible = (
            (state == states.MN)
            & (setting == settings.INSTITUTIONAL)
            & np.where(
                mn_is_admit_or_discharge,
                mn_comm_eligible,
                np.round(mn_spenddown64, 6) <= np.round(wv_proj_coc64, 6),
            )
        )
        # Missouri (RSMo § 208.010; MO DSS MHABD Manual §§ 0805.015.30,
        # 0815.030.00-.20): 209(b) pure institutional vendor-surplus screen
        # with no 300% cap. Counts ordinary bank interest; excludes unreduced
        # SSI (§ 0815.030.05); deducts $50 PNA, verified/made-available
        # community spouse allotment (with court-ordered floor), dependent
        # family allotment, and health premiums / uncovered medical expenses.
        # Under § 0815.030.15, when admitted after the 1st of the request month,
        # surplus begins the 1st of the following month ($0 surplus in admission
        # month); eligible iff vendor surplus <= non-acute cost of care.
        mo_cs_pna64 = _recover_cents(
            max_(person("mo_medicaid_ltss_child_support_pna_increase", period), 0)
        )
        mo_pna64 = float(p.mo.medically_needy.personal_needs_allowance) + mo_cs_pna64
        mo_fam64 = _recover_cents(
            max_(person("mo_medicaid_ltss_family_allowance", period), 0)
        )
        mo_ssi_excl64 = np.where(
            ~cur_b11_ov_active,
            np.minimum(
                _recover_cents(max_(person("medicaid_ltss_ssi_income", period), 0)),
                cur_wi_gross_ci,
            ),
            0.0,
        )
        mo_midmonth_entry = np.asarray(
            person("mo_medicaid_ltss_entered_facility_after_first_of_month", period),
            dtype=bool,
        )
        mo_surplus64 = np.where(
            mo_midmonth_entry,
            0.0,
            np.maximum(
                cur_wi_gross_ci
                - mo_ssi_excl64
                - mo_pna64
                - mo_csma64
                - mo_fam64
                - cur_mn_exp64,
                0.0,
            ),
        )
        mo_institutional_mn_eligible = (
            (state == states.MO)
            & (setting == settings.INSTITUTIONAL)
            & (np.round(mo_surplus64, 6) <= np.round(wv_proj_coc64, 6))
        )
        # Connecticut (Approved SPA CT-20-0003 pp. 12, 23-24, 37; 42 CFR
        # § 435.831(g); UPM §§ 5030.10, 5030.15, 5045.10, 5520.20(B); DSS L01
        # § 2540.88): coherent individual vs same-room couple living-arrangement
        # budget, 6-month loop across mid-period MNIL transitions, per-member
        # $562 unearned disregard, and IRWE deducted before halving earned income.
        ct_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        if np.any((state == states.CT) & (setting == settings.INSTITUTIONAL)):
            from policyengine_us.tools.ltss_mn_inputs import (
                compute_ct_same_room_budgets64,
            )

            ct_b = compute_ct_same_room_budgets64(person, period, parameters)
            ct_institutional_mn_eligible = (
                (state == states.CT)
                & (setting == settings.INSTITUTIONAL)
                & np.where(
                    ct_b["ct_is_couple"] & ~ct_b["ct_choose_ind"],
                    ct_b["ct_cpl_mn_ok"],
                    ct_b["ct_ind_mn_ok"],
                )
            )
        # Illinois (89 Ill. Adm. Code §§ 120.20, 120.61(c)-(d),(f), 120.330(c),
        # 120.360(e), 120.362; 42 CFR § 435.831(g)(1); IDHS MR #26.11):
        # Pure 1-month institutional medically needy spenddown (no 300% cap,
        # no Miller Trust): per-payment cents truncation across individual
        # income sources, $25 standard AABD exemption, aged/disabled earned
        # exemption ($20 + 1/2 of next $60, max $50; $85 + 1/2 remainder if
        # blind), over $1,330 single / $1,803 couple 100% FPL standard, offset
        # by projected Medicaid-rate institutional care (42 CFR § 435.831(g)(1),
        # conflict us-il:medicaid-ltss-projected-cost-of-care-rate over
        # § 120.61(d)(3) private-pay projection) plus incurred medical expenses.
        il_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        if np.any((state == states.IL) & (setting == settings.INSTITUTIONAL)):
            from policyengine_us.tools.ltss_mn_inputs import (
                compute_il_spenddown_excess64,
            )

            il_proj_rate64 = np.where(nc_is_hosp_cur, 0.0, cur_coc64)
            il_inc_fac64 = _with_residual64(
                max_(
                    person("medicaid_ltss_incurred_facility_care_expenses", period), 0
                ),
                person(
                    "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                    period,
                ),
            )
            il_fac_offset64 = np.where(il_inc_fac64 > 0.0, il_inc_fac64, il_proj_rate64)
            il_excess64, il_is_couple = compute_il_spenddown_excess64(
                person, period, parameters
            )
            il_offset64 = np.where(
                il_is_couple,
                person.marital_unit.sum(il_fac_offset64)
                + person.marital_unit.sum(cur_mn_exp64),
                il_fac_offset64 + cur_mn_exp64,
            )
            il_institutional_mn_eligible = (
                (state == states.IL)
                & (setting == settings.INSTITUTIONAL)
                & (np.round(il_excess64, 6) <= np.round(il_offset64, 6))
            )
        # Maine (10-144 C.M.R. ch. 332, Parts 2, 7, 10, 14, 17, Chart 5;
        # 42 CFR § 435.831(g)(1)):
        # - Part 17 exclusions (me_medicaid_ltss_excluded_income & state/local
        #   GA) apply BEFORE the 300% cap and BEFORE federal $20 / $65+1/2.
        # - Nursing facilities (§§ 14-1.1(II), 14-5.2, 14-5.2.2): strict < $2,982
        #   individual cap; strictly < private-pay rate ceiling (fails closed if
        #   missing); 6-month deductible over Chart 5 PIL ($315 ind / $341 cpl)
        #   projected strictly at Medicaid reimbursement rate (cur_coc64 per
        #   42 CFR § 435.831(g)(1), conflict us-me:medicaid-ltss-projected-cost-of-care-rate)
        #   plus incurred medical expenses.
        # - Acute hospitals (§ 14-1.1(I)(A), Parts 7 & 10): inclusive <= $2,982
        #   individual cap; over-cap uses single federal $20 disregard for a
        #   couple, $55 ind / $80 couple state disregard, $315 / $341 PIL, $0
        #   projected care, and accumulates explicit bills within the same
        #   6-month deductible period.
        me_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        me_special_eligible_ok = np.ones(person.count, dtype=bool)
        if np.any((state == states.ME) & (setting == settings.INSTITUTIONAL)):
            from policyengine_us.tools.ltss_mn_inputs import (
                compute_me_same_room_budgets64,
            )

            me_b = compute_me_same_room_budgets64(person, period, parameters)
            me_special_eligible_ok = np.where(
                me_b["me_is_couple"] & ~me_b["me_choose_ind"],
                me_b["me_cpl_special_ok"],
                me_b["me_ind_special_ok"],
            )
            me_institutional_mn_eligible = (
                (state == states.ME)
                & (setting == settings.INSTITUTIONAL)
                & np.where(
                    me_b["me_is_couple"] & ~me_b["me_choose_ind"],
                    me_b["me_cpl_mn_ok"],
                    me_b["me_ind_mn_ok"],
                )
            )
        # New Hampshire (N.H. Code Admin. R. He-W 854.02(f), 854.15, 854.16(a),
        # 854.20, 854.21, 858.04(b) [SPA NH-25-0019 p. 7 $939 PIL eff. 7/1/2025],
        # 858.05(a)-(c), 876.01(b),(c),(f), 878.01):
        # Hybrid 300% nursing facility cap (<= $2,982; no Miller Trust) +
        # medically needy NF eligibility when net income (gross unearned +
        # earned after $65+1/2 or $85+1/2 blind disregard, minus allowable
        # He-W 854.02(f)(3)/854.20/854.21 deductions; no $13 standard disregard
        # per He-W 854.16(a)) <= monthly Medicaid NF rate (preserved until
        # redetermination on nh_medicaid_ltss_monthly_facility_rate per
        # He-W 876.01(f)), OR 1-month / elected 6-month in-and-out medically
        # needy spenddown to $939 PIL using month-specific NF cost of care +
        # incurred medical expenses + unused prior medical debts (He-W 878.01).
        nh_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        if np.any((state == states.NH) & (setting == settings.INSTITUTIONAL)):
            from policyengine_core import periods as _nh_pe_periods

            _nh_sim = getattr(person, "simulation", None)
            _nh_bn = getattr(_nh_sim, "branch_name", "default")
            _nh_sit = getattr(_nh_sim, "situation_input", None)
            if not isinstance(_nh_sit, dict):
                _nh_sit = getattr(_nh_sim, "_ltss_builder_input", None)
            _nh_sit_ppl = _nh_sit.get("people", {}) if isinstance(_nh_sit, dict) else {}
            _nh_pids = list(getattr(person, "ids", ()))

            def _nh_row_explicit_in_sit(v_name, tp_obj):
                if not _nh_sit_ppl:
                    return None
                raw_def = getattr(_nh_sim, "default_input_period", None) or getattr(
                    _nh_sim, "default_calculation_period", None
                )
                try:
                    def_p = (
                        _nh_pe_periods.period(str(raw_def))
                        if raw_def is not None
                        else None
                    )
                except Exception:
                    def_p = None
                rm = np.zeros(person.count, dtype=bool)
                any_found = False
                sit_vals = list(_nh_sit_ppl.values())
                n_sit = len(sit_vals)
                for i_r in range(person.count):
                    pid_r = _nh_pids[i_r] if i_r < len(_nh_pids) else None
                    pd_r = _nh_sit_ppl.get(pid_r) if pid_r is not None else None
                    if pd_r is None and n_sit > 0 and person.count % n_sit == 0:
                        pd_r = sit_vals[i_r % n_sit]
                    if not isinstance(pd_r, dict) or v_name not in pd_r:
                        continue
                    v_in = pd_r.get(v_name)
                    if v_in is None:
                        continue
                    if isinstance(v_in, dict):
                        for ks, vv in v_in.items():
                            if vv is None:
                                continue
                            try:
                                kp_o = _nh_pe_periods.period(str(ks))
                            except Exception:
                                continue
                            if kp_o == tp_obj or kp_o.contains(tp_obj):
                                rm[i_r] = True
                                any_found = True
                                break
                    elif def_p is not None and (
                        def_p == tp_obj or def_p.contains(tp_obj)
                    ):
                        rm[i_r] = True
                        any_found = True
                # Also mark rows supplied via an axis on v_name (including explicit $0).
                sit_axes = _nh_sit.get("axes") if isinstance(_nh_sit, dict) else None
                if isinstance(sit_axes, list) and n_sit > 0:
                    for dim_ax in sit_axes:
                        if not isinstance(dim_ax, list):
                            continue
                        for ax_it in dim_ax:
                            if (
                                not isinstance(ax_it, dict)
                                or ax_it.get("name") != v_name
                            ):
                                continue
                            ax_p_raw = ax_it.get("period") or raw_def
                            try:
                                ax_p_o = (
                                    _nh_pe_periods.period(str(ax_p_raw))
                                    if ax_p_raw is not None
                                    else None
                                )
                            except Exception:
                                ax_p_o = None
                            if ax_p_o is not None and (
                                ax_p_o == tp_obj or ax_p_o.contains(tp_obj)
                            ):
                                ax_idx = int(ax_it.get("index", 0))
                                if 0 <= ax_idx < n_sit:
                                    rm[ax_idx::n_sit] = True
                                    any_found = True
                return rm if any_found else None

            def _nh_is_runtime_rate_period(rh_obj, p_i):
                cur_s = _nh_sim
                seen_b = set()
                # Track the tightest branch-creation sequence along the walk up
                # to each ancestor so nested branches ignore any ancestor write
                # made after the intervening branch forked, while preserving
                # earlier pre-branch writes even after a later ancestor overwrite.
                max_allowed_seq = None
                while cur_s is not None:
                    b_c = getattr(cur_s, "branch_name", "default")
                    if b_c not in seen_b:
                        seen_b.add(b_c)
                        rt_map = getattr(cur_s, "_ltss_runtime_rate_periods", None)
                        if isinstance(rt_map, dict) and (b_c, p_i) in rt_map:
                            raw_seqs = rt_map[(b_c, p_i)]
                            seq_list = (
                                raw_seqs if isinstance(raw_seqs, tuple) else (raw_seqs,)
                            )
                            valid_write = (
                                True
                                if max_allowed_seq is None
                                else any(ws <= max_allowed_seq for ws in seq_list)
                            )
                            if (
                                valid_write
                                and rh_obj.get_array(p_i, branch_name=_nh_bn)
                                is not None
                            ):
                                return True
                    cur_br_seq = getattr(cur_s, "_ltss_rate_branch_seq", None)
                    if cur_br_seq is not None:
                        max_allowed_seq = (
                            cur_br_seq
                            if max_allowed_seq is None
                            else min(max_allowed_seq, cur_br_seq)
                        )
                    cur_s = getattr(cur_s, "parent_branch", None)
                return False

            def _nh_sparse_carry_rate64(tp_obj):
                """Preserve each applicant's NH monthly Medicaid facility rate
                until redetermination (He-W 876.01(f)) even when an unrelated
                peer supplies a later month's rate, while honoring runtime
                Simulation.set_input redeterminations and explicit $0 rates."""
                cur_val = _recover_cents(
                    max_(person("nh_medicaid_ltss_monthly_facility_rate", tp_obj), 0)
                )
                if _nh_sim is None:
                    return cur_val, cur_val > 0.0
                rh = person.get_holder("nh_medicaid_ltss_monthly_facility_rate")
                if rh is None:
                    return cur_val, cur_val > 0.0
                in_ps = sorted(
                    [
                        p_i
                        for p_i in rh.get_input_periods(branch_name=_nh_bn)
                        if p_i.start <= tp_obj.start
                    ],
                    key=lambda p_i: p_i.start,
                    reverse=True,
                )
                if not in_ps:
                    return cur_val, cur_val > 0.0
                out_r = np.zeros(person.count, dtype=np.float64)
                resolved = np.zeros(person.count, dtype=bool)
                for p_i in in_ps:
                    arr_i = _recover_cents(
                        max_(person("nh_medicaid_ltss_monthly_facility_rate", p_i), 0)
                    )
                    if _nh_is_runtime_rate_period(rh, p_i):
                        exp_i = np.ones(person.count, dtype=bool)
                    else:
                        exp_i = _nh_row_explicit_in_sit(
                            "nh_medicaid_ltss_monthly_facility_rate", p_i
                        )
                        if exp_i is None:
                            exp_i = arr_i > 0.0
                    take = (~resolved) & exp_i
                    out_r = np.where(take, arr_i, out_r)
                    resolved = resolved | take
                    if np.all(resolved):
                        break
                return np.where(resolved, out_r, cur_val), resolved

            def _nh_explicit_income_streams(tp_obj):
                """Return separate per-row masks `(has_unearned, has_earned)` for
                explicit monthly income in `tp_obj` so a $0 wage update never
                erases projected unearned income in an elected 6-month budget."""
                has_agg = (
                    np.asarray(
                        person("medicaid_ltss_countable_income_override", tp_obj),
                        dtype=np.float64,
                    )
                    >= 0.0
                ) | (
                    np.asarray(
                        person(
                            "medicaid_ltss_individual_countable_income_override",
                            tp_obj,
                        ),
                        dtype=np.float64,
                    )
                    >= 0.0
                )
                if _nh_sim is not None:
                    for v_mk, mk_n in (
                        (
                            "medicaid_ltss_countable_income",
                            "medicaid_ltss_countable_income_explicit_marker",
                        ),
                        (
                            "medicaid_ltss_individual_countable_income",
                            "medicaid_ltss_individual_countable_income_explicit_marker",
                        ),
                    ):
                        vh = person.get_holder(v_mk)
                        if vh is not None and tp_obj in vh.get_input_periods(
                            branch_name=_nh_bn
                        ):
                            mk_a = np.asarray(person(mk_n, tp_obj), dtype=bool)
                            has_agg = has_agg | (
                                mk_a
                                if np.any(mk_a)
                                else np.ones(person.count, dtype=bool)
                            )
                _rep_u_h = (
                    person.get_holder("medicaid_ltss_reported_gross_unearned_income")
                    if _nh_sim is not None
                    else None
                )
                _rep_u_in = (
                    _rep_u_h is None
                    or tp_obj in _rep_u_h.get_input_periods(branch_name=_nh_bn)
                    or tp_obj.this_year
                    in _rep_u_h.get_input_periods(branch_name=_nh_bn)
                )
                _rep_e_h = (
                    person.get_holder("medicaid_ltss_reported_gross_earned_income")
                    if _nh_sim is not None
                    else None
                )
                _rep_e_in = (
                    _rep_e_h is None
                    or tp_obj in _rep_e_h.get_input_periods(branch_name=_nh_bn)
                    or tp_obj.this_year
                    in _rep_e_h.get_input_periods(branch_name=_nh_bn)
                )
                has_u = (
                    has_agg
                    | (
                        _rep_u_in
                        & (
                            np.asarray(
                                person(
                                    "medicaid_ltss_reported_gross_unearned_income",
                                    tp_obj,
                                ),
                                dtype=np.float64,
                            )
                            != -1.0
                        )
                    )
                    | (
                        np.asarray(
                            person(
                                "medicaid_ltss_gross_unearned_income_override", tp_obj
                            ),
                            dtype=np.float64,
                        )
                        >= 0.0
                    )
                )
                has_e = (
                    has_agg
                    | (
                        _rep_e_in
                        & (
                            np.asarray(
                                person(
                                    "medicaid_ltss_reported_gross_earned_income", tp_obj
                                ),
                                dtype=np.float64,
                            )
                            != -1.0
                        )
                    )
                    | (
                        np.asarray(
                            person(
                                "medicaid_ltss_gross_earned_income_override", tp_obj
                            ),
                            dtype=np.float64,
                        )
                        >= 0.0
                    )
                )
                return has_u, has_e, has_agg

            def _nh_month_vals(tp, use_cur=False, carry_income=None):
                if use_cur:
                    t_gross_ci = cur_wi_gross_ci
                    t_earned = cur_mn_earned64
                    t_coc = np.where(nc_is_hosp_cur, 0.0, cur_coc64)
                    t_exp = cur_mn_exp64
                    t_is_hosp = nc_is_hosp_cur
                else:
                    _, _, t_coc_raw, t_exp, t_gross_ci, t_earned = (
                        _abd_mn_month_balance(tp, return_b11_details=True)[:6]
                    )
                    t_is_hosp = np.asarray(
                        person("medicaid_ltss_is_hospital_inpatient", tp), dtype=bool
                    )
                    t_coc = np.where(t_is_hosp, 0.0, t_coc_raw)
                has_exp_u_tp, has_exp_e_tp, has_agg_tp = _nh_explicit_income_streams(tp)
                # Batch 15 R12 P1 #3: Match pathway routing when an explicit
                # aggregate countable total coexists with higher gross wages
                # by bounding earned income at the countable total.
                t_earned = np.where(
                    has_agg_tp, np.minimum(t_earned, t_gross_ci), t_earned
                )
                t_net_u = np.maximum(t_gross_ci - t_earned, 0.0)
                t_excl_ni_raw = max_(person("medicaid_ltss_excluded_non_income", tp), 0)
                t_excl_ni_res = person(
                    "medicaid_ltss_excluded_non_income_precision_residual", tp
                )
                t_excl_ni = np.where(
                    t_excl_ni_res != 0,
                    np.maximum(_with_residual64(t_excl_ni_raw, t_excl_ni_res), 0.0),
                    _recover_cents(t_excl_ni_raw),
                )
                t_excl_u_tp = t_excl_ni + _recover_cents(
                    max_(person("medicaid_ltss_va_aid_and_attendance_income", tp), 0)
                )
                # Batch 15 R11 P1 #1: Only reconstruct pre-exclusion gross when
                # tp did NOT supply an aggregate countable-income override;
                # aggregate countable totals must carry net without reapplying
                # later-month exclusions.
                t_gross_u = np.where(has_agg_tp, t_net_u, t_net_u + t_excl_u_tp)
                t_nb_raw = _recover_cents(
                    max_(person("medicaid_ltss_qit_adjusted_needs_based_income", tp), 0)
                )
                t_sl_nb = _recover_cents(
                    max_(
                        person("medicaid_ltss_state_local_needs_based_assistance", tp),
                        0,
                    )
                )
                t_nb_cnt = np.maximum(t_nb_raw - t_sl_nb, 0.0)
                # Batch 15 R8/R9 P1 #3: Always compute whether `tp` explicitly
                # reported needs-based income (including explicit $0) so month
                # 2's explicit $0 persists into month 3 when carried forward.
                _nb_exp_tp = np.zeros(person.count, dtype=bool)
                if _nh_sim is not None:
                    for _nb_vn in (
                        "medicaid_ltss_qit_adjusted_needs_based_income",
                        "medicaid_ltss_needs_based_income",
                        "medicaid_ltss_state_local_needs_based_assistance",
                    ):
                        _nb_h = person.get_holder(_nb_vn)
                        if _nb_h is not None and tp in _nb_h.get_input_periods(
                            branch_name=_nh_bn
                        ):
                            _nb_rm = _nh_row_explicit_in_sit(_nb_vn, tp)
                            _nb_exp_tp = _nb_exp_tp | (
                                _nb_rm
                                if _nb_rm is not None
                                else np.ones(person.count, dtype=bool)
                            )
                carried_earned_by_ym = None
                if carry_income is not None:
                    (
                        c_u,
                        c_has_u,
                        c_u_is_agg,
                        c_e,
                        c_has_e,
                        c_nb,
                        carried_earned_by_ym,
                    ) = carry_income
                    carry_u_m = (~has_exp_u_tp) & c_has_u
                    t_gross_u = np.where(carry_u_m, c_u, t_gross_u)
                    t_net_u = np.where(
                        carry_u_m,
                        np.maximum(c_u - np.where(c_u_is_agg, 0.0, t_excl_u_tp), 0.0),
                        t_net_u,
                    )
                    t_nb_cnt = np.where(
                        carry_u_m & (~_nb_exp_tp) & (t_nb_raw == 0.0), c_nb, t_nb_cnt
                    )
                    t_earned = np.where((~has_exp_e_tp) & c_has_e, c_e, t_earned)
                t_blind = np.asarray(person("is_blind", tp.this_year), dtype=bool)
                tp_ssi_ex = parameters(tp).gov.ssa.ssi.income.exclusions
                t_gen_ex = float(tp_ssi_ex.general)
                t_earn_ex = float(tp_ssi_ex.earned)
                t_keep_share = 1.0 - float(tp_ssi_ex.earned_share)
                # He-W 854.15(b)-(d), 20 C.F.R. § 416.1112(c)(3)-(7), & POMS SI
                # 00810.420 (Batch 15 R12 P1 #1): Compute self-consistent APTD
                # ($65 + unused $20 + student excl + IRWE) and ANB ($85, no
                # student excl, no IRWE) earned budgets separately and choose
                # the lower lawful budget for dual blind+disabled applicants
                # (never combining ANB $85 with APTD student exclusion or IRWE).
                t_non_nb_u = np.maximum(t_net_u - t_nb_cnt, 0.0)
                t_un20_aptd = np.maximum(t_gen_ex - t_non_nb_u, 0.0)
                # Adopted He-W 854.02(f) & 20 C.F.R. § 416.1112(c)(6): deduct
                # qualifying IRWE before halving earned income; honor expired
                # SSDI via ssdi_active_in_period (never raw annual SSDI).
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_financial_pathway import (
                    ssdi_active_in_period as _nh_ssdi_active,
                )

                t_age_nh, _ = compute_ltss_month_age(person, tp, branch_name=_nh_bn)
                t_dis_nh = (
                    np.asarray(person("is_ssi_disabled", tp.this_year), dtype=bool)
                    | np.asarray(person("is_disabled", tp.this_year), dtype=bool)
                    | np.asarray(
                        person("meets_ssi_disability_criteria", tp.this_year),
                        dtype=bool,
                    )
                    | _nh_ssdi_active(person, tp)
                )
                t_stu_p = tp_ssi_ex.blind_or_disabled_working_student
                t_reg_stu = np.asarray(
                    person("medicaid_ltss_is_ssi_regularly_attending_student", tp),
                    dtype=bool,
                )
                t_reg_stu_exp = np.asarray(
                    person(
                        "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker",
                        tp,
                    ),
                    dtype=bool,
                )
                t_ft_stu = np.asarray(
                    person("is_full_time_student", tp.this_year), dtype=bool
                )
                t_stu_att = np.where(t_reg_stu_exp, t_reg_stu, t_reg_stu | t_ft_stu)
                # Batch 15 R10 P1 #3 (He-W 854.15(b)-(d)): The SSI student
                # earned-income exclusion applies to APTD (disabled) applicants;
                # blind-only ANB applicants receive the He-W 854.15(c)-(d)
                # $85 + 1/2 disregard absent an approved employment plan.
                t_stu_elig = (
                    t_stu_att & (t_age_nh < float(t_stu_p.age_limit)) & t_dis_nh
                )
                t_stu_excl = np.zeros(person.count, dtype=np.float64)
                if np.any(t_stu_elig):
                    nh_stu_mo = float(t_stu_p.amount)
                    nh_stu_cap = float(t_stu_p.cap)
                    nh_stu_used = np.zeros(person.count, dtype=np.float64)
                    _nh_ssi_h = (
                        person.get_holder("ssi")
                        if _nh_sim is not None
                        and "ssi" in _nh_sim.tax_benefit_system.variables
                        else None
                    )
                    _nh_ssi_in_ps = (
                        set(_nh_ssi_h.get_input_periods(branch_name=_nh_bn))
                        & set(_nh_ssi_h.get_known_periods(branch_name=_nh_bn))
                        if _nh_ssi_h is not None
                        else set()
                    )
                    for prev_m in range(1, tp.start.month):
                        prev_p = tp.offset(prev_m - tp.start.month, "month")
                        p_reg = np.asarray(
                            person(
                                "medicaid_ltss_is_ssi_regularly_attending_student",
                                prev_p,
                            ),
                            dtype=bool,
                        )
                        p_reg_exp = np.asarray(
                            person(
                                "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker",
                                prev_p,
                            ),
                            dtype=bool,
                        )
                        p_ft = np.asarray(
                            person("is_full_time_student", prev_p.this_year),
                            dtype=bool,
                        )
                        p_att = np.where(p_reg_exp, p_reg, p_reg | p_ft)
                        p_age, _ = compute_ltss_month_age(
                            person, prev_p, branch_name=_nh_bn
                        )
                        # Batch 15 R10 P1 #4 (SSA POMS SI 00820.510): Track
                        # prior-month annual student exclusion usage whenever
                        # prior SSI receipt OR the auxiliary prior-month
                        # student-exclusion flag is present.
                        p_ssi_cash = np.zeros(person.count, dtype=bool)
                        if prev_p in _nh_ssi_in_ps:
                            p_ssi_cash = p_ssi_cash | (person("ssi", prev_p) > 0)
                        if prev_p.this_year in _nh_ssi_in_ps:
                            p_ssi_cash = p_ssi_cash | (
                                person("ssi", prev_p.this_year) > 0
                            )
                        p_prior_ssi = (
                            receives_ssi_for_period(person, prev_p, branch_name=_nh_bn)
                            | (person("medicaid_ltss_ssi_income", prev_p) > 0)
                            | p_ssi_cash
                        )
                        p_ok = (
                            t_stu_elig
                            & p_att
                            & (p_age < float(t_stu_p.age_limit))
                            & (
                                p_prior_ssi
                                | np.asarray(
                                    person(
                                        "medicaid_ltss_prior_month_student_exclusion_eligible",
                                        prev_p,
                                    ),
                                    dtype=bool,
                                )
                            )
                        )
                        p_e = _recover_cents(
                            max_(
                                person("medicaid_ltss_gross_earned_income", prev_p),
                                0,
                            )
                        )
                        if carried_earned_by_ym is not None:
                            _ce_p = carried_earned_by_ym.get(
                                (prev_p.start.year, prev_p.start.month)
                            )
                            if _ce_p is not None:
                                p_e = _ce_p
                        p_ex = np.where(
                            p_ok,
                            np.minimum(
                                np.minimum(p_e, nh_stu_mo),
                                np.maximum(nh_stu_cap - nh_stu_used, 0.0),
                            ),
                            0.0,
                        )
                        nh_stu_used = nh_stu_used + p_ex
                    t_stu_excl = np.where(
                        t_stu_elig,
                        np.minimum(
                            np.minimum(t_earned, nh_stu_mo),
                            np.maximum(nh_stu_cap - nh_stu_used, 0.0),
                        ),
                        0.0,
                    )
                t_earned_post_stu = np.maximum(t_earned - t_stu_excl, 0.0)
                t_irwe_elig_aptd = t_dis_nh & (
                    (t_age_nh < 65)
                    | np.asarray(
                        person(
                            "medicaid_ltss_received_disability_payments_before_age_65",
                            tp,
                        ),
                        dtype=bool,
                    )
                )
                t_irwe_aptd = np.where(
                    t_irwe_elig_aptd,
                    np.minimum(
                        _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_impairment_related_work_expenses", tp
                                ),
                                0,
                            )
                        ),
                        t_earned_post_stu,
                    ),
                    0.0,
                )
                t_net_e_aptd = t_keep_share * np.maximum(
                    t_earned_post_stu - t_un20_aptd - t_earn_ex - t_irwe_aptd, 0.0
                )
                t_net_e_anb = t_keep_share * np.maximum(
                    t_earned - (t_gen_ex + t_earn_ex), 0.0
                )
                t_net_e = np.where(
                    t_blind & t_dis_nh,
                    np.minimum(t_net_e_aptd, t_net_e_anb),
                    np.where(t_blind, t_net_e_anb, t_net_e_aptd),
                )
                t_ded = _recover_cents(
                    max_(
                        person("nh_medicaid_ltss_allowable_income_deductions", tp),
                        0,
                    )
                )
                t_net = np.maximum(t_net_u + t_net_e - t_ded, 0.0)
                # 42 C.F.R. § 435.831(d),(i)(2): include actual incurred
                # facility care bills (medicaid_ltss_incurred_facility_care_expenses,
                # single-month, non-carried, including Core formula reforms) in
                # BOTH 1-month and 6-month spenddowns.
                t_inc_fac_ref = (
                    eval_reformed_sparse_var_core(
                        person,
                        tp,
                        parameters,
                        "medicaid_ltss_incurred_facility_care_expenses",
                        branch_name=_nh_bn,
                    )
                    if _nh_sim is not None
                    else None
                )
                if t_inc_fac_ref is not None:
                    t_inc_fac_in = True
                    t_inc_fac = np.maximum(
                        np.asarray(t_inc_fac_ref, dtype=np.float64), 0.0
                    )
                else:
                    t_inc_fac_h = (
                        person.get_holder(
                            "medicaid_ltss_incurred_facility_care_expenses"
                        )
                        if _nh_sim is not None
                        else None
                    )
                    t_inc_fac_in = (
                        t_inc_fac_h is not None
                        and tp in t_inc_fac_h.get_input_periods(branch_name=_nh_bn)
                    )
                    t_inc_fac = np.where(
                        t_inc_fac_in,
                        _with_residual64(
                            max_(
                                person(
                                    "medicaid_ltss_incurred_facility_care_expenses", tp
                                ),
                                0,
                            ),
                            person(
                                "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                                tp,
                            ),
                        ),
                        0.0,
                    )
                t_prior = _with_residual64(
                    max_(
                        person("nh_medicaid_ltss_prior_unused_medical_expenses", tp),
                        0,
                    ),
                    person(
                        "nh_medicaid_ltss_prior_unused_medical_expenses_precision_residual",
                        tp,
                    ),
                )
                t_pil = float(
                    parameters(
                        tp
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial.nh.medically_needy.income_level
                )
                # 42 C.F.R. § 435.831(d),(i)(2): when actual incurred facility
                # care charges (medicaid_ltss_incurred_facility_care_expenses)
                # are supplied for a month, they REPLACE projected care cost
                # (t_coc) rather than double-counting both for the same month.
                t_has_inc_fac = np.asarray(t_inc_fac_in, dtype=bool) & (t_inc_fac > 0.0)
                t_eff_fac = np.where(t_has_inc_fac, t_inc_fac, t_coc)
                return (
                    t_net,
                    t_pil,
                    t_coc,
                    t_eff_fac,
                    t_exp,
                    t_prior,
                    t_is_hosp,
                    t_gross_u,
                    t_earned,
                    t_nb_cnt,
                    _nb_exp_tp,
                )

            (
                nh_net64,
                nh_pil,
                nh_coc64,
                nh_eff_fac64,
                nh_exp64,
                nh_prior64,
                nh_is_hosp,
                nh_cur_u64,
                nh_cur_earned64,
                _,
                _,
            ) = _nh_month_vals(period, use_cur=True)
            _nh_rate_raw, _nh_rate_res = _nh_sparse_carry_rate64(period)
            nh_rate_in64 = np.where(nh_is_hosp, 0.0, _nh_rate_raw)
            nh_rate_explicit = _nh_rate_res & (~nh_is_hosp)
            nh_fac_rate64 = np.where(nh_rate_explicit, nh_rate_in64, nh_coc64)
            nh_stage1 = (nh_fac_rate64 > 0.0) & (
                np.round(nh_net64, 6) <= np.round(nh_fac_rate64, 6)
            )
            nh_stage2_1m = np.round(np.maximum(nh_net64 - nh_pil, 0.0), 6) <= np.round(
                nh_eff_fac64 + nh_exp64 + nh_prior64, 6
            )
            nh_elects_6m = np.asarray(
                person("nh_medicaid_ltss_elects_six_month_in_and_out", period),
                dtype=bool,
            )
            nh_stage2_6m = np.zeros(person.count, dtype=bool)
            nh_eff_net_stage1 = nh_net64
            if np.any(
                (state == states.NH)
                & (setting == settings.INSTITUTIONAL)
                & nh_elects_6m
            ):
                nh_off_arr = np.clip(
                    np.asarray(
                        person(
                            "nh_medicaid_ltss_in_and_out_budget_start_offset", period
                        ),
                        dtype=int,
                    ),
                    0,
                    5,
                )
                nh_active_6m = (
                    (state == states.NH)
                    & (setting == settings.INSTITUTIONAL)
                    & nh_elects_6m
                )
                for o_val in sorted({int(o) for o in nh_off_arr[nh_active_6m]}):
                    m_mask = nh_active_6m & (nh_off_arr == o_val)
                    w_start = period.offset(-o_val, "month")
                    sd_6m = np.zeros(person.count, dtype=np.float64)
                    exp_6m = np.zeros(person.count, dtype=np.float64)
                    last_u = np.zeros(person.count, dtype=np.float64)
                    last_u_is_agg = np.zeros(person.count, dtype=bool)
                    last_nb = np.zeros(person.count, dtype=np.float64)
                    has_prior_u = np.zeros(person.count, dtype=bool)
                    last_earned = np.zeros(person.count, dtype=np.float64)
                    has_prior_e = np.zeros(person.count, dtype=bool)
                    carried_earned_by_ym = {}
                    for k in range(6):
                        kp = w_start.offset(k, "month")
                        (
                            k_net,
                            k_pil,
                            k_coc,
                            k_eff_fac,
                            k_exp,
                            k_prior,
                            _,
                            k_u,
                            k_earned,
                            k_nb_cnt,
                            k_nb_exp,
                        ) = _nh_month_vals(
                            kp,
                            use_cur=(kp == period),
                            carry_income=(
                                last_u,
                                has_prior_u,
                                last_u_is_agg,
                                last_earned,
                                has_prior_e,
                                last_nb,
                                carried_earned_by_ym,
                            ),
                        )
                        carried_earned_by_ym[(kp.start.year, kp.start.month)] = k_earned
                        k_has_u, k_has_e, k_has_agg = _nh_explicit_income_streams(kp)
                        last_u = np.where(k_has_u, k_u, last_u)
                        last_u_is_agg = np.where(
                            k_has_agg,
                            True,
                            np.where(k_has_u, False, last_u_is_agg),
                        )
                        last_nb = np.where(k_has_u | k_nb_exp, k_nb_cnt, last_nb)
                        has_prior_u = has_prior_u | k_has_u
                        last_earned = np.where(k_has_e, k_earned, last_earned)
                        has_prior_e = has_prior_e | k_has_e
                        if k == o_val:
                            nh_eff_net_stage1 = np.where(
                                m_mask, k_net, nh_eff_net_stage1
                            )
                        sd_6m = sd_6m + np.maximum(k_net - k_pil, 0.0)
                        if k <= o_val:
                            exp_6m = exp_6m + k_eff_fac + k_exp + k_prior
                    nh_stage2_6m = np.where(
                        m_mask,
                        np.round(sd_6m, 6) <= np.round(exp_6m, 6),
                        nh_stage2_6m,
                    )
            nh_stage1 = (nh_fac_rate64 > 0.0) & (
                np.round(nh_eff_net_stage1, 6) <= np.round(nh_fac_rate64, 6)
            )
            nh_stage2 = np.where(nh_elects_6m, nh_stage2_6m, nh_stage2_1m)
            nh_institutional_mn_eligible = (
                (state == states.NH)
                & (setting == settings.INSTITUTIONAL)
                & (nh_stage1 | nh_stage2)
            )
        # Vermont (13-001-002 Code Vt. R. §§ 8.05(k)(3), 8.06; 13-001-004
        # § 24.04(c),(e); 13-001-005 §§ 29.04(d)(4), 29.14(b),(g), 30.02(c);
        # DVHA Standards Change Version 5 p. 3): coherent optional couple vs
        # individual budgets with IRWE & BWE deductions across pathway, income,
        # and resources.
        vt_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        vt_special_ok = np.ones(person.count, dtype=bool)
        if np.any((state == states.VT) & (setting == settings.INSTITUTIONAL)):
            _vt_b = compute_vt_couple_budgets64(person, period, parameters)
            vt_special_ok = _vt_b["vt_special_ok"]
            vt_institutional_mn_eligible = (
                (state == states.VT)
                & (setting == settings.INSTITUTIONAL)
                & _vt_b["vt_mn_ok"]
            )
        # Hawaii (Haw. Code R. §§ 17-1719-10, 17-1719-11(d), 17-1719-11.1(a)(1),
        # 17-1719-11.1(a)(3), 17-1724.1-53, 17-1724.1-56(1)-(8), 17-1730.1-11 to
        # -13; 42 U.S.C. §§ 1382a(b)(4)(A), 1396a(r)(2)(A); 42 C.F.R.
        # § 435.121(e)(5), (f); SPA HI-19-0001 pp. 12, 20):
        # Mandatory Categorically Needy (HAR § 17-1719-11.1(a)(1): aged, blind,
        # or disabled SSI/SSP recipients or SSI-eligible applicants at the SSI
        # FBR excluding SSI cash, with categorical spenddown for SSI
        # beneficiaries) and Optional Categorically Needy (HAR § 17-1719-11.1(a)(3),
        # 100% HI FPL: $1,500 Jan 1-12 / $1,530 eff. Jan 13, 2026 ind; $2,027 /
        # $2,075 couple for aged >= 65 in the eligibility month or disabled, NOT
        # non-SSI blind-only) route to SPECIAL_INCOME; Medically Needy spenddown
        # over $469 ind / $632 couple MNIL with federal post-halving BWE capped
        # per blind spouse and mandatory whole-dollar flooring routes to
        # INSTITUTIONAL_MEDICALLY_NEEDY. Same-room couples use the more
        # advantageous of joint vs. separate.
        hi_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        hi_ocn_ok = np.zeros(person.count, dtype=bool)
        if np.any((state == states.HI) & (setting == settings.INSTITUTIONAL)):
            hi_coc64 = np.where(nc_is_hosp_cur, 0.0, cur_coc64)
            # HI approved SPA HI-19-0001 p. 24 (Batch 15 R8/R9 P1 #10): actual
            # incurred facility care bills (including Core formula reforms)
            # replace projected care cost when supplied for the spenddown month.
            _hi_inc_fac_ref = (
                eval_reformed_sparse_var_core(
                    person,
                    period,
                    parameters,
                    "medicaid_ltss_incurred_facility_care_expenses",
                    branch_name=branch_name,
                )
                if getattr(person, "simulation", None) is not None
                else None
            )
            if _hi_inc_fac_ref is not None:
                _hi_inc_fac64 = np.maximum(
                    np.asarray(_hi_inc_fac_ref, dtype=np.float64), 0.0
                )
            else:
                _hi_inc_fac_h = (
                    person.get_holder("medicaid_ltss_incurred_facility_care_expenses")
                    if getattr(person, "simulation", None) is not None
                    else None
                )
                _hi_inc_fac_in = (
                    _hi_inc_fac_h is not None
                    and period
                    in _hi_inc_fac_h.get_input_periods(branch_name=branch_name)
                )
                _hi_inc_fac64 = np.where(
                    _hi_inc_fac_in,
                    _with_residual64(
                        max_(
                            person(
                                "medicaid_ltss_incurred_facility_care_expenses", period
                            ),
                            0,
                        ),
                        person(
                            "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                            period,
                        ),
                    ),
                    0.0,
                )
            hi_coc64 = np.where(_hi_inc_fac64 > 0.0, _hi_inc_fac64, hi_coc64)
            _hi_res = compute_hi_ltss_net_and_ocn64(person, period, parameters)
            hi_ocn_ok = _hi_res["hi_ocn_ok"]
            _hi_eff_cpl = (_hi_res["hi_au_size"] == 2) & (~_hi_res["hi_use_sep"])
            hi_eff_offset64 = np.where(
                _hi_eff_cpl,
                np.asarray(
                    person.marital_unit.sum(hi_coc64 + cur_mn_exp64),
                    dtype=np.float64,
                ),
                hi_coc64 + cur_mn_exp64,
            )
            hi_mn_ok = np.round(
                np.maximum(_hi_res["hi_net64"] - _hi_res["hi_mnil_lim"], 0.0), 6
            ) <= np.round(hi_eff_offset64, 6)
            hi_institutional_mn_eligible = (
                (state == states.HI) & (setting == settings.INSTITUTIONAL) & hi_mn_ok
            )
        # California (Cal. Welf. & Inst. Code §§ 14005.12(d)(1), 14006;
        # California (Cal. Welf. & Inst. Code §§ 14005.12, 14005.13, 14006.2;
        # 22 CCR §§ 50555.2, 50563, 50605, 50653(a)(2), 50657; CA State Plan
        # Att. 2.6-A pp. 12-13; ACWDL 26-02):
        # Pure institutional Medi-Cal Share-of-Cost screen (no 300% cap, no
        # Miller Trust). Excludes tagged temporary SSI (§ 1611(e)(1)(E)/(G)),
        # deducts verified/made-available CSMA (flat federal max $4,066.50 MMMNA),
        # dependent family allocation, and pre-rounding health insurance premiums
        # (ca_medicaid_ltss_health_insurance_premiums per § 50555.2), rounds net
        # nonexempt income half-up to the nearest dollar (§ 50653(a)(2)(D)), and
        # subtracts maintenance need ($35 PNA + min(70% therapeutic wages, 70%
        # of $600 1-person MNL) per § 50605(a)(2), or explicit
        # ca_medicaid_ltss_maintenance_need_allowance override for partial-month,
        # verified 6-month home upkeep, or disabled-relative support). Ordinary
        # incurred medical bills (medicaid_ltss_medically_needy_expenses) apply
        # AFTER rounding toward meeting SOC (§ 50657): eligible iff SOC <= care + bills.
        ca_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        if np.any((state == states.CA) & (setting == settings.INSTITUTIONAL)):
            ca_coc64 = np.where(nc_is_hosp_cur, 0.0, cur_coc64)
            ca_base_pna64 = float(p.ca.medically_needy.personal_needs_allowance)
            ca_ther_wages64 = _recover_cents(
                max_(person("ca_medicaid_ltss_therapeutic_wages", period), 0)
            )
            ca_ther_rate = float(p.ca.medically_needy.therapeutic_wages_rate)
            ca_mnl_1p = float(p.ca.medically_needy.maintenance_need_level_one_person)
            ca_ther_add64 = np.minimum(
                ca_ther_rate * ca_ther_wages64, ca_ther_rate * ca_mnl_1p
            )
            ca_mn_ov64 = _recover_cents(
                person("ca_medicaid_ltss_maintenance_need_allowance", period)
            )
            ca_pna64 = np.where(
                ca_mn_ov64 >= 0.0,
                ca_mn_ov64,
                ca_base_pna64 + ca_ther_add64,
            )
            ca_fam64 = _recover_cents(
                max_(person("ca_medicaid_ltss_family_allowance", period), 0)
            )
            ca_prem64 = _recover_cents(
                max_(person("ca_medicaid_ltss_health_insurance_premiums", period), 0)
            )
            ca_ssi_excl64 = np.where(
                ~cur_b11_ov_active,
                np.minimum(
                    _recover_cents(max_(person("medicaid_ltss_ssi_income", period), 0)),
                    cur_wi_gross_ci,
                ),
                0.0,
            )
            ca_net_nonexempt64 = np.maximum(
                cur_wi_gross_ci - ca_ssi_excl64 - ca_csma64 - ca_fam64 - ca_prem64,
                0.0,
            )
            ca_net_rounded64 = np.floor(ca_net_nonexempt64 + 0.5 + 1e-9)
            ca_soc64 = np.maximum(ca_net_rounded64 - ca_pna64, 0.0)
            ca_institutional_mn_eligible = (
                (state == states.CA)
                & (setting == settings.INSTITUTIONAL)
                & (np.round(ca_soc64, 6) <= np.round(ca_coc64 + cur_mn_exp64, 6))
            )
        # New York (N.Y. SSL §§ 366, 366-c; 18 NYCRR §§ 360-4.8, 360-4.9,
        # 360-4.10; NY ADM 03-1 p. 10; NYS DOH GIS 26 MA/03 & GIS 26 MA/05):
        # Permanent absence uses chronic-care NAMI budgeting (no 300% cap, no
        # Miller Trust): excludes tagged SSI (§ 360-4.9(a)(5)(iii)), deducts
        # PNA ($35 Article 31, $55 Article 28 SSI/SSP per SSL § 366(2)(a)(10),
        # $50 ordinary Article 28, or reduced VA pension up to $90 per
        # § 360-4.9(a)(1)), verified/made-available CSMA (flat federal max
        # $4,066.50 MMMNA; court-ordered floor), family allowance, and health
        # premiums / uncovered medical expenses net of any portion already used
        # to offset excess resources under 18 NYCRR § 360-4.8 / ADM 03-1 p. 10.
        # Entry/partial-month or temporary stays (ny_medicaid_ltss_is_entry_or_temporary_stay)
        # use 18 NYCRR § 360-4.10(b)(3) SSI-related community budgeting plus
        # actual incoming spouse contributions against the $1,836 1-person MNIL.
        ny_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        if np.any((state == states.NY) & (setting == settings.INSTITUTIONAL)):
            ny_coc64 = np.where(nc_is_hosp_cur, 0.0, cur_coc64)
            ny_is_art31 = np.asarray(
                person("ny_medicaid_ltss_is_article_31_facility", period), dtype=bool
            )
            ny_ssi_raw64 = _recover_cents(
                max_(person("medicaid_ltss_ssi_income", period), 0)
            )
            # 18 NYCRR § 360-4.9(a)(5)(iii) & 42 U.S.C. § 1396a(o): chronic-care
            # NAMI excludes protected temporary SSI continuation payments
            # (§ 1611(e)(1)(E)/(G)), and receipt of those SSI payments ALSO
            # qualifies an Article 28 resident for the statutory $55 SSI/SSP
            # PNA under N.Y. SSL § 366(2)(a)(10).
            ny_temp_ssi_raw64 = _recover_cents(
                max_(
                    person(
                        "ny_medicaid_ltss_temporary_ssi_continuation_income", period
                    ),
                    0,
                )
            )
            ny_is_ssi_cat = (
                np.asarray(
                    person("ny_medicaid_ltss_is_ssi_or_ssp_eligible", period),
                    dtype=bool,
                )
                | (ny_ssi_raw64 > 0.0)
                | (ny_temp_ssi_raw64 > 0.0)
                | receives_ssi_for_period(person, period, branch_name=branch_name)
            )
            # Candidate: us-ny:medicaid-ltss-ssi-pna-55-vs-50
            # N.Y. SSL § 366(2)(a)(10)(i)(A) grants the $55 SSI/SSP PNA strictly
            # to residents of Article 28 residential health care facilities
            # (nursing facilities), NOT permanent-absence acute care hospitals
            # (which receive $50 under 18 NYCRR § 360-4.9(a)(1)).
            ny_base_pna64 = np.where(
                ny_is_art31,
                float(p.ny.medically_needy.article_31_personal_needs_allowance),
                np.where(
                    ny_is_ssi_cat & (~nc_is_hosp_cur),
                    float(p.ny.medically_needy.ssi_ssp_personal_needs_allowance),
                    float(p.ny.medically_needy.personal_needs_allowance),
                ),
            )
            ny_va_red_raw64 = _recover_cents(
                max_(person("ny_medicaid_ltss_reduced_va_pension_income", period), 0)
            )
            ny_va_cap64 = float(p.ny.medically_needy.reduced_va_pension_cap)
            ny_pna64 = np.where(
                ny_va_red_raw64 > 0.0,
                np.minimum(ny_va_red_raw64, ny_va_cap64),
                ny_base_pna64,
            )
            ny_ssi_excl64 = np.where(
                ~cur_b11_ov_active,
                np.minimum(ny_temp_ssi_raw64, cur_wi_gross_ci),
                0.0,
            )
            ny_fam64 = _recover_cents(
                max_(person("ny_medicaid_ltss_family_allowance", period), 0)
            )
            # Unified resource-liability and medical-bill allocation matching
            # medicaid_ltss_csra_resource_eligible (18 NYCRR § 360-4.8;
            # 03 OMM/ADM-1 p. 10; 91 ADM-17 p. 9): excess countable resources
            # respect spousal refusal, pre-1989 rules, continuing transfer caps,
            # and temporary-stay couple limits, and consume combined incurred
            # bills (medicaid_ltss_cost_of_care + medicaid_ltss_medically_needy_expenses)
            # first before the remainder offsets NAMI or entry spenddown.
            ny_is_entry_temp = np.asarray(
                person("ny_medicaid_ltss_is_entry_or_temporary_stay", period),
                dtype=bool,
            )
            ny_au_size = person(
                "medicaid_ltss_non_delaware_assistance_unit_size", period
            )
            ny_has_cs = np.asarray(
                person("medicaid_ltss_has_community_spouse", period), dtype=bool
            )
            ny_is_temp_couple = ny_is_entry_temp & (ny_au_size == 2) & (~ny_has_cs)
            ny_res_lim64 = np.where(
                ny_is_temp_couple,
                float(p.ny.resources.couple),
                float(p.ny.resources.individual),
            )
            ny_own_cents = person("medicaid_ltss_countable_resources_cents", period)
            ny_cr_raw_f32 = np.asarray(
                max_(person("medicaid_ltss_countable_resources", period), 0),
                dtype=np.float32,
            )
            ny_cr_res = np.asarray(
                person("medicaid_ltss_countable_resources_precision_residual", period),
                dtype=np.float32,
            )
            ny_ind_cr_f32 = np.asarray(
                max_(person("medicaid_ltss_individual_countable_resources", period), 0),
                dtype=np.float32,
            )
            ny_ind_cr_res = np.asarray(
                person(
                    "medicaid_ltss_individual_countable_resources_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            ny_cr_sim = getattr(person, "simulation", None)
            ny_cr_h = (
                person.get_holder("medicaid_ltss_countable_resources")
                if ny_cr_sim is not None
                else None
            )
            ny_cr_dir_in = ny_cr_h is not None and (
                period in ny_cr_h.get_input_periods(branch_name=branch_name)
            )
            ny_cr_row_dir = np.full(person.count, bool(ny_cr_dir_in), dtype=bool)
            if ny_cr_dir_in and ny_cr_sim is not None:
                ny_cr_mk_h = person.get_holder(
                    "medicaid_ltss_countable_resources_explicit_marker"
                )
                if ny_cr_mk_h is not None and period in ny_cr_mk_h.get_input_periods(
                    branch_name=branch_name
                ):
                    ny_cr_row_dir = np.asarray(
                        person(
                            "medicaid_ltss_countable_resources_explicit_marker", period
                        ),
                        dtype=bool,
                    )
            ny_cr_row_dir = ny_cr_row_dir | (ny_own_cents >= 0)
            ny_dir_res64 = np.where(
                ny_own_cents >= 0,
                ny_own_cents.astype(np.float64) / 100.0,
                np.where(
                    ny_cr_res != 0.0,
                    ny_cr_raw_f32.astype(np.float64) + ny_cr_res.astype(np.float64),
                    _recover_cents(ny_cr_raw_f32),
                ),
            )
            ny_ind_res64 = np.where(
                ny_ind_cr_res != 0.0,
                ny_ind_cr_f32.astype(np.float64) + ny_ind_cr_res.astype(np.float64),
                _recover_cents(ny_ind_cr_f32),
            )
            ny_own_res64 = np.where(ny_cr_row_dir, ny_dir_res64, ny_ind_res64)
            ny_sp_cents = person(
                "medicaid_ltss_community_spouse_countable_resources_cents", period
            )
            ny_sp_f32_raw = np.asarray(
                max_(
                    person(
                        "medicaid_ltss_community_spouse_countable_resources", period
                    ),
                    0,
                ),
                dtype=np.float32,
            )
            ny_sp_dir_row = _row_explicit_input_in_sim(
                person,
                period,
                "medicaid_ltss_community_spouse_countable_resources",
                branch_name=branch_name,
            )
            ny_sp_ext_f32 = np.asarray(
                max_(
                    person(
                        "medicaid_ltss_non_delaware_community_spouse_countable_resources",
                        period,
                    ),
                    0,
                ),
                dtype=np.float32,
            )
            ny_sp_mu_f32 = np.asarray(
                person.marital_unit.sum(ny_ind_cr_f32) - ny_ind_cr_f32,
                dtype=np.float32,
            )
            ny_sp_f32 = np.where(
                ny_sp_dir_row,
                ny_sp_f32_raw,
                np.where(
                    person.marital_unit.nb_persons() == 2,
                    ny_sp_mu_f32,
                    ny_sp_ext_f32,
                ),
            )
            ny_sp_res_dir = np.asarray(
                person(
                    "medicaid_ltss_community_spouse_countable_resources_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            ny_sp_res_ext = np.asarray(
                person(
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            ny_sp_mu_res = np.asarray(
                person.marital_unit.sum(ny_ind_cr_res) - ny_ind_cr_res,
                dtype=np.float32,
            )
            ny_sp_res = np.where(
                ny_sp_dir_row,
                ny_sp_res_dir,
                np.where(
                    person.marital_unit.nb_persons() == 2,
                    ny_sp_mu_res,
                    ny_sp_res_ext,
                ),
            )
            ny_sp_res64 = np.where(
                ny_sp_cents >= 0,
                ny_sp_cents.astype(np.float64) / 100.0,
                np.where(
                    ny_sp_res != 0.0,
                    ny_sp_f32.astype(np.float64) + ny_sp_res.astype(np.float64),
                    _recover_cents(ny_sp_f32),
                ),
            )
            ny_is_init = np.asarray(
                person("medicaid_ltss_is_initial_eligibility_determination", period),
                dtype=bool,
            )
            ny_pre_1989 = np.asarray(
                person(
                    "ny_medicaid_ltss_first_institutionalized_before_sept_30_1989",
                    period,
                ),
                dtype=bool,
            )
            ny_refusal = np.asarray(
                person("medicaid_ltss_community_spouse_refusal_exception", period),
                dtype=bool,
            )
            if np.any(ny_refusal):
                ny_sim_ref = getattr(person, "simulation", None)
                ny_ref_has_p_in = False
                ny_ref_has_f = False
                if ny_sim_ref is not None:
                    ny_ref_v = ny_sim_ref.tax_benefit_system.variables.get(
                        "medicaid_ltss_community_spouse_refusal_exception"
                    )
                    if ny_ref_v is not None and (
                        ny_ref_v.get_formula(period) is not None
                        or getattr(ny_ref_v, "adds", None) is not None
                        or getattr(ny_ref_v, "subtracts", None) is not None
                    ):
                        ny_ref_has_f = True
                    ny_ref_h = person.get_holder(
                        "medicaid_ltss_community_spouse_refusal_exception"
                    )
                    if ny_ref_h is not None:
                        ny_ref_has_p_in = period in set(
                            ny_ref_h.get_input_periods(branch_name=branch_name)
                        )
                if not ny_ref_has_f and not ny_ref_has_p_in:
                    ny_refusal = np.zeros(person.count, dtype=bool)
            # Exact float64 CSRA recovery matching medicaid_ltss_csra_resource_eligible
            # so cent-exact boundaries above $131,072 (e.g., $150,000.05) never lose
            # precision in NAMI excess-resource calculation.
            ny_csra_f32 = np.asarray(
                max_(person("medicaid_ltss_csra", period), 0), dtype=np.float32
            )
            ny_csra_res = np.asarray(
                person("medicaid_ltss_csra_precision_residual", period),
                dtype=np.float32,
            )
            ny_csra_snap_cents = person(
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
                period,
            )
            ny_csra_snap_f32 = np.asarray(
                person(
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                    period,
                ),
                dtype=np.float32,
            )
            ny_csra_snap_res = np.asarray(
                person(
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            ny_csra_h = (
                person.get_holder("medicaid_ltss_csra")
                if ny_cr_sim is not None
                else None
            )
            ny_csra_dir = ny_csra_h is not None and (
                period in ny_csra_h.get_input_periods(branch_name=branch_name)
            )
            ny_csra_ov_exp = np.asarray(
                person("medicaid_ltss_csra_override", period) >= 0, dtype=bool
            )
            ny_csra_row_exp = (
                np.full(person.count, bool(ny_csra_dir), dtype=bool) | ny_csra_ov_exp
            )
            if ny_csra_dir and ny_cr_sim is not None:
                ny_csra_mk_h = person.get_holder("medicaid_ltss_csra_explicit_marker")
                if (
                    ny_csra_mk_h is not None
                    and period
                    in ny_csra_mk_h.get_input_periods(branch_name=branch_name)
                ):
                    ny_csra_row_exp = (
                        np.asarray(
                            person("medicaid_ltss_csra_explicit_marker", period),
                            dtype=bool,
                        )
                        | ny_csra_ov_exp
                    )
            ny_csra_snap_exact64 = np.where(
                ny_csra_snap_cents >= 0,
                ny_csra_snap_cents.astype(np.float64) / 100.0,
                ny_csra_snap_f32.astype(np.float64)
                + ny_csra_snap_res.astype(np.float64),
            )
            ny_csra_floor64 = float(
                max(p.ny.csra.state_minimum, p.federal.csra.minimum)
            )
            ny_csra_from_snap64 = np.minimum(
                np.maximum(
                    ny_csra_snap_exact64 * float(p.federal.csra.snapshot_share),
                    ny_csra_floor64,
                ),
                float(p.federal.csra.maximum),
            )
            ny_csra_has_snap_exact = (~ny_csra_row_exp) & (
                (ny_csra_snap_cents >= 0) | (ny_csra_snap_res != 0.0)
            )
            ny_csra_val64 = np.where(
                ny_csra_res != 0.0,
                ny_csra_f32.astype(np.float64) + ny_csra_res.astype(np.float64),
                np.where(
                    ny_csra_has_snap_exact,
                    ny_csra_from_snap64,
                    _recover_cents(ny_csra_f32),
                ),
            )
            ny_await_cents = person(
                "medicaid_ltss_csra_resources_awaiting_transfer_cents", period
            )
            ny_await_f32 = np.asarray(
                max_(
                    person("medicaid_ltss_csra_resources_awaiting_transfer", period), 0
                ),
                dtype=np.float32,
            )
            ny_await_res = np.asarray(
                person(
                    "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            ny_await_xfer64 = np.where(
                ny_await_cents >= 0,
                ny_await_cents.astype(np.float64) / 100.0,
                np.where(
                    ny_await_res != 0.0,
                    ny_await_f32.astype(np.float64) + ny_await_res.astype(np.float64),
                    _recover_cents(ny_await_f32),
                ),
            )
            ny_xfer_dis64 = np.minimum(np.maximum(ny_await_xfer64, 0.0), ny_csra_val64)
            ny_mu_is_2 = person.marital_unit.nb_persons() == 2
            ny_ind_row_exp = _row_explicit_input_in_sim(
                person,
                period,
                "medicaid_ltss_individual_countable_resources",
                branch_name=branch_name,
            )
            ny_mu_has_ind_res = np.asarray(
                person.marital_unit.any(ny_ind_row_exp | (ny_ind_res64 > 0.0)),
                dtype=bool,
            )
            ny_mu_has_agg_res = np.asarray(
                person.marital_unit.any(ny_cr_row_dir), dtype=bool
            )
            ny_mu_max_agg_res64 = np.asarray(
                person.marital_unit.max(np.where(ny_cr_row_dir, ny_dir_res64, 0.0)),
                dtype=np.float64,
            )
            ny_own_or_couple_res64 = np.where(
                ny_is_temp_couple & ny_mu_is_2,
                np.where(
                    ny_mu_has_ind_res,
                    np.asarray(person.marital_unit.sum(ny_ind_res64), dtype=np.float64),
                    np.where(
                        ny_mu_has_agg_res,
                        ny_mu_max_agg_res64,
                        np.asarray(
                            person.marital_unit.sum(ny_ind_res64), dtype=np.float64
                        ),
                    ),
                ),
                ny_own_res64,
            )
            ny_ord_init_excess64 = np.maximum(
                ny_own_res64 + ny_sp_res64 - ny_csra_val64 - ny_res_lim64, 0.0
            )
            ny_ref_init_excess64 = np.maximum(ny_own_res64 - ny_res_lim64, 0.0)
            ny_init_cs_excess64 = np.where(
                ny_refusal,
                np.minimum(ny_ord_init_excess64, ny_ref_init_excess64),
                ny_ord_init_excess64,
            )
            ny_excess_res64 = np.where(
                ny_has_cs & (~ny_pre_1989) & ny_is_init,
                ny_init_cs_excess64,
                np.where(
                    ny_has_cs & (~ny_pre_1989) & (~ny_is_init),
                    np.maximum(ny_own_res64 - ny_xfer_dis64 - ny_res_lim64, 0.0),
                    np.maximum(ny_own_or_couple_res64 - ny_res_lim64, 0.0),
                ),
            )
            ny_tot_bills_row64 = ny_coc64 + cur_mn_exp64
            ny_tot_bills64 = np.where(
                ny_is_temp_couple & ny_mu_is_2,
                np.asarray(
                    person.marital_unit.sum(ny_tot_bills_row64), dtype=np.float64
                ),
                ny_tot_bills_row64,
            )
            ny_res_offset64 = np.minimum(ny_excess_res64, ny_tot_bills64)
            ny_rem_bills64 = np.maximum(ny_tot_bills64 - ny_res_offset64, 0.0)
            ny_nami_before_bills64 = np.maximum(
                cur_wi_gross_ci - ny_ssi_excl64 - ny_pna64 - ny_csma64 - ny_fam64,
                0.0,
            )
            ny_chronic_ok = np.round(ny_nami_before_bills64, 6) <= np.round(
                ny_rem_bills64, 6
            )
            ny_cs_contrib64 = _recover_cents(
                max_(
                    person(
                        "ny_medicaid_ltss_community_spouse_actual_contribution", period
                    ),
                    0,
                )
            )
            ny_entry_ci64 = cur_abd_mn_ci + ny_cs_contrib64
            if np.any(ny_is_temp_couple & ny_mu_is_2):
                _, _, _, _, ny_ssi_comps = _abd_mn_month_balance(
                    period, return_components=True
                )
                ny_ssi_ex = parameters(period).gov.ssa.ssi.income.exclusions
                (
                    ny_comb_un,
                    ny_nb_bar,
                    ny_comb_ea,
                    ny_irwe,
                    ny_bwe,
                ) = ny_ssi_comps
                ny_comb_nb = np.asarray(
                    person.marital_unit.sum(ny_nb_bar), dtype=np.float64
                )
                ny_gen_u = np.minimum(
                    np.maximum(ny_comb_un - ny_comb_nb, 0.0),
                    float(ny_ssi_ex.general),
                )
                ny_rem_gen = np.maximum(float(ny_ssi_ex.general) - ny_gen_u, 0.0)
                ny_comb_irwe = np.asarray(
                    person.marital_unit.sum(ny_irwe), dtype=np.float64
                )
                ny_comb_bwe = np.asarray(
                    person.marital_unit.sum(ny_bwe), dtype=np.float64
                )
                ny_comb_ce = np.maximum(
                    np.maximum(
                        ny_comb_ea
                        - ny_rem_gen
                        - float(ny_ssi_ex.earned)
                        - ny_comb_irwe,
                        0.0,
                    )
                    * (1.0 - float(ny_ssi_ex.earned_share))
                    - ny_comb_bwe,
                    0.0,
                )
                ny_couple_ci64 = np.maximum(ny_comb_un - ny_gen_u, 0.0) + ny_comb_ce
                ny_ov_any = np.asarray(
                    person.marital_unit.any(cur_b11_ov_active), dtype=bool
                )
                ny_entry_ci64 = np.where(
                    ny_is_temp_couple & ny_mu_is_2,
                    np.where(
                        ny_ov_any,
                        np.asarray(
                            person.marital_unit.sum(cur_abd_mn_ci), dtype=np.float64
                        ),
                        ny_couple_ci64,
                    ),
                    ny_entry_ci64,
                )
            ny_entry_mnil64 = np.where(
                ny_is_temp_couple,
                float(p.ny.medically_needy.couple_income_level),
                float(p.ny.medically_needy.income_level),
            )
            ny_entry_excess64 = np.maximum(ny_entry_ci64 - ny_entry_mnil64, 0.0)
            # 18 NYCRR § 360-4.8(c)(2)(i): acute inpatient hospital coverage
            # uses a 6-month spenddown period; once excess income for the
            # 6-month period is met by incurred bills (e.g., a $600 July bill
            # clearing 6 * $100), eligibility carries through the remaining
            # months of that 6-month coverage period.
            ny_acute_mos = int(
                round(float(p.ny.medically_needy.acute_inpatient_spenddown_months))
            )
            ny_entry_ok = np.round(ny_entry_excess64, 6) <= np.round(ny_rem_bills64, 6)
            ny_acute_active = (
                (state == states.NY)
                & (setting == settings.INSTITUTIONAL)
                & ny_is_entry_temp
                & nc_is_hosp_cur
            )
            if np.any(ny_acute_active):
                ny_set_h_w = (
                    person.get_holder("medicaid_ltss_setting")
                    if ny_cr_sim is not None
                    else None
                )
                ny_set_in_ps = (
                    set(ny_set_h_w.get_input_periods(branch_name=branch_name))
                    if ny_set_h_w is not None
                    else set()
                )
                ny_exp_h_w = (
                    person.get_holder("medicaid_ltss_medically_needy_expenses")
                    if ny_cr_sim is not None
                    else None
                )
                ny_exp_in_ps = (
                    set(ny_exp_h_w.get_input_periods(branch_name=branch_name))
                    if ny_exp_h_w is not None
                    else set()
                )
                ny_total_cont = np.zeros(person.count, dtype=np.int64)
                ny_still = ny_acute_active.copy()
                ny_max_scan = 0
                if ny_set_in_ps:
                    ny_earliest = min(p_s.start for p_s in ny_set_in_ps)
                    ny_max_scan = max(
                        0,
                        (period.start.year - ny_earliest.year) * 12
                        + (period.start.month - ny_earliest.month),
                    )
                for back in range(1, ny_max_scan + 1):
                    if not np.any(ny_still):
                        break
                    pm_ny = period.offset(-back, "month")
                    if not any(pp.contains(pm_ny) for pp in ny_set_in_ps):
                        break
                    pm_set_ny = person("medicaid_ltss_setting", pm_ny)
                    pm_ok_ny = (
                        (pm_set_ny == pm_set_ny.possible_values.INSTITUTIONAL)
                        & np.asarray(
                            person("medicaid_ltss_is_hospital_inpatient", pm_ny),
                            dtype=bool,
                        )
                        & np.asarray(
                            person(
                                "ny_medicaid_ltss_is_entry_or_temporary_stay", pm_ny
                            ),
                            dtype=bool,
                        )
                    )
                    ny_still = ny_still & pm_ok_ny
                    ny_total_cont = np.where(ny_still, back, ny_total_cont)
                ny_start_off = ny_total_cont % ny_acute_mos
                ny_prior_ex64 = np.zeros(person.count, dtype=np.float64)
                ny_prior_bills64 = np.zeros(person.count, dtype=np.float64)
                max_ny_back = int(np.max(ny_start_off)) if person.count else 0
                for back in range(1, max_ny_back + 1):
                    in_ny_win = ny_acute_active & (ny_start_off >= back)
                    if not np.any(in_ny_win):
                        continue
                    pm_ny = period.offset(-back, "month")
                    _, pm_abd_ny, _, pm_exp_ny, pm_ssi_comps_ny = _abd_mn_month_balance(
                        pm_ny, return_components=True
                    )
                    pm_cs_c = _recover_cents(
                        max_(
                            person(
                                "ny_medicaid_ltss_community_spouse_actual_contribution",
                                pm_ny,
                            ),
                            0,
                        )
                    )
                    pm_ci_ny = pm_abd_ny + pm_cs_c
                    # Batch 16 R6 P1 #4: For NY temporary-stay couples, sum the
                    # couple's prior-month gross income with ONE $20 disregard
                    # (matching current-month couple budgeting) instead of
                    # testing each spouse's individual income against the couple
                    # MNIL.
                    if np.any(ny_is_temp_couple & ny_mu_is_2):
                        pm_ssi_ex = parameters(pm_ny).gov.ssa.ssi.income.exclusions
                        (
                            pm_comb_un,
                            pm_nb_bar,
                            pm_comb_ea,
                            pm_irwe,
                            pm_bwe,
                        ) = pm_ssi_comps_ny
                        pm_comb_nb = np.asarray(
                            person.marital_unit.sum(pm_nb_bar), dtype=np.float64
                        )
                        pm_gen_u = np.minimum(
                            np.maximum(pm_comb_un - pm_comb_nb, 0.0),
                            float(pm_ssi_ex.general),
                        )
                        pm_rem_gen = np.maximum(
                            float(pm_ssi_ex.general) - pm_gen_u, 0.0
                        )
                        pm_comb_irwe = np.asarray(
                            person.marital_unit.sum(pm_irwe), dtype=np.float64
                        )
                        pm_comb_bwe = np.asarray(
                            person.marital_unit.sum(pm_bwe), dtype=np.float64
                        )
                        pm_comb_ce = np.maximum(
                            np.maximum(
                                pm_comb_ea
                                - pm_rem_gen
                                - float(pm_ssi_ex.earned)
                                - pm_comb_irwe,
                                0.0,
                            )
                            * (1.0 - float(pm_ssi_ex.earned_share))
                            - pm_comb_bwe,
                            0.0,
                        )
                        pm_couple_ci = (
                            np.maximum(pm_comb_un - pm_gen_u, 0.0) + pm_comb_ce
                        )
                        pm_ov_m = (
                            np.asarray(
                                person(
                                    "medicaid_ltss_individual_countable_income_override",
                                    pm_ny,
                                ),
                                dtype=np.float64,
                            )
                            >= 0.0
                        )
                        pm_ov_any = np.asarray(
                            person.marital_unit.any(pm_ov_m), dtype=bool
                        )
                        pm_ci_ny = np.where(
                            ny_is_temp_couple & ny_mu_is_2,
                            np.where(
                                pm_ov_any,
                                np.asarray(
                                    person.marital_unit.sum(pm_abd_ny),
                                    dtype=np.float64,
                                ),
                                pm_couple_ci,
                            ),
                            pm_ci_ny,
                        )
                    pm_p_ny = parameters(
                        pm_ny
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial.ny
                    pm_mnil_ny = np.where(
                        ny_is_temp_couple,
                        float(pm_p_ny.medically_needy.couple_income_level),
                        float(pm_p_ny.medically_needy.income_level),
                    )
                    pm_bills_ny = (
                        pm_exp_ny
                        if pm_ny in ny_exp_in_ps
                        else np.zeros(person.count, dtype=np.float64)
                    )
                    pm_bills_ny = np.where(
                        ny_is_temp_couple & ny_mu_is_2,
                        np.asarray(
                            person.marital_unit.sum(pm_bills_ny), dtype=np.float64
                        ),
                        pm_bills_ny,
                    )
                    # Batch 16 R6 P1 #3: Under 18 NYCRR § 360-4.8 / NY MRG p. 198,
                    # prior-month medical bills already consumed to offset excess
                    # resources in pm_ny cannot be reused for income spenddown.
                    pm_cr_cents_ny = person(
                        "medicaid_ltss_countable_resources_cents", pm_ny
                    )
                    pm_cr_f32_ny = np.asarray(
                        max_(person("medicaid_ltss_countable_resources", pm_ny), 0),
                        dtype=np.float32,
                    )
                    pm_cr_res_ny = np.asarray(
                        person(
                            "medicaid_ltss_countable_resources_precision_residual",
                            pm_ny,
                        ),
                        dtype=np.float32,
                    )
                    pm_ind_f32_ny = np.asarray(
                        max_(
                            person(
                                "medicaid_ltss_individual_countable_resources", pm_ny
                            ),
                            0,
                        ),
                        dtype=np.float32,
                    )
                    pm_ind_res_ny = np.asarray(
                        person(
                            "medicaid_ltss_individual_countable_resources_precision_residual",
                            pm_ny,
                        ),
                        dtype=np.float32,
                    )
                    pm_cr_row_dir_ny = _row_explicit_input_in_sim(
                        person,
                        pm_ny,
                        "medicaid_ltss_countable_resources",
                        branch_name=branch_name,
                    ) | (pm_cr_cents_ny >= 0)
                    pm_dir_r64_ny = np.where(
                        pm_cr_cents_ny >= 0,
                        pm_cr_cents_ny.astype(np.float64) / 100.0,
                        np.where(
                            pm_cr_res_ny != 0.0,
                            pm_cr_f32_ny.astype(np.float64)
                            + pm_cr_res_ny.astype(np.float64),
                            _recover_cents(pm_cr_f32_ny),
                        ),
                    )
                    pm_ind_r64_ny = np.where(
                        pm_ind_res_ny != 0.0,
                        pm_ind_f32_ny.astype(np.float64)
                        + pm_ind_res_ny.astype(np.float64),
                        _recover_cents(pm_ind_f32_ny),
                    )
                    pm_own_r64_ny = np.where(
                        pm_cr_row_dir_ny, pm_dir_r64_ny, pm_ind_r64_ny
                    )
                    pm_ind_row_exp_ny = _row_explicit_input_in_sim(
                        person,
                        pm_ny,
                        "medicaid_ltss_individual_countable_resources",
                        branch_name=branch_name,
                    )
                    pm_mu_has_ind_ny = np.asarray(
                        person.marital_unit.any(
                            pm_ind_row_exp_ny | (pm_ind_r64_ny > 0.0)
                        ),
                        dtype=bool,
                    )
                    pm_mu_has_agg_ny = np.asarray(
                        person.marital_unit.any(pm_cr_row_dir_ny), dtype=bool
                    )
                    pm_mu_max_agg_ny = np.asarray(
                        person.marital_unit.max(
                            np.where(pm_cr_row_dir_ny, pm_dir_r64_ny, 0.0)
                        ),
                        dtype=np.float64,
                    )
                    pm_res_ny = np.where(
                        ny_is_temp_couple & ny_mu_is_2,
                        np.where(
                            pm_mu_has_ind_ny,
                            np.asarray(
                                person.marital_unit.sum(pm_ind_r64_ny),
                                dtype=np.float64,
                            ),
                            np.where(
                                pm_mu_has_agg_ny,
                                pm_mu_max_agg_ny,
                                np.asarray(
                                    person.marital_unit.sum(pm_ind_r64_ny),
                                    dtype=np.float64,
                                ),
                            ),
                        ),
                        pm_own_r64_ny,
                    )
                    pm_res_lim_ny = np.where(
                        ny_is_temp_couple,
                        float(pm_p_ny.resources.couple),
                        float(pm_p_ny.resources.individual),
                    )
                    pm_res_ex_ny = np.maximum(pm_res_ny - pm_res_lim_ny, 0.0)
                    pm_bills_ny = np.maximum(pm_bills_ny - pm_res_ex_ny, 0.0)
                    ny_prior_ex64 = np.where(
                        in_ny_win,
                        ny_prior_ex64 + np.maximum(pm_ci_ny - pm_mnil_ny, 0.0),
                        ny_prior_ex64,
                    )
                    ny_prior_bills64 = np.where(
                        in_ny_win,
                        ny_prior_bills64 + pm_bills_ny,
                        ny_prior_bills64,
                    )
                ny_rem_mos = (ny_acute_mos - ny_start_off).astype(np.float64)
                ny_6m_liab64 = ny_prior_ex64 + ny_entry_excess64 * ny_rem_mos
                ny_6m_bills64 = ny_prior_bills64 + np.where(
                    period in ny_exp_in_ps,
                    ny_rem_bills64,
                    0.0,
                )
                ny_acute_ok = np.round(ny_6m_liab64, 6) <= np.round(ny_6m_bills64, 6)
                ny_entry_ok = np.where(ny_acute_active, ny_acute_ok, ny_entry_ok)
            ny_institutional_mn_eligible = (
                (state == states.NY)
                & (setting == settings.INSTITUTIONAL)
                & np.where(ny_is_entry_temp, ny_entry_ok, ny_chronic_ok)
            )
        # District of Columbia (29 DCMR §§ 9516, 9800-9804; CMS-approved SPA
        # DC-22-0014 p. 18; DHCF Transmittal 26-02): Hybrid 300% Special Income
        # Standard (<= $2,982; no Miller Trust) + 6-month continuous medically
        # needy spend-down over the DC MNIL ($856.90 individual / $902.00 couple).
        # Satisfaction carries across the 6-month budget period without repeating
        # one-time incurred bills; couples (assistance_unit_size == 2) combine
        # marital-unit countable income; SSI recipients are categorically exempt
        # (29 DCMR § 9801.2).
        dc_institutional_mn_eligible = np.zeros(person.count, dtype=bool)
        dc_special_income_couple_override_mask = np.zeros(person.count, dtype=bool)
        dc_special_income_couple_ok = np.zeros(person.count, dtype=bool)
        if np.any((state == states.DC) & (setting == settings.INSTITUTIONAL)):
            dc_coc64 = np.where(nc_is_hosp_cur, 0.0, cur_coc64)
            dc_au_size = person(
                "medicaid_ltss_non_delaware_assistance_unit_size", period
            )
            dc_is_couple = dc_au_size == 2
            dc_mnil = np.where(
                dc_is_couple,
                float(p.dc.medically_needy.income_level.couple),
                float(p.dc.medically_needy.income_level.individual),
            )
            dc_mos = int(float(p.dc.medically_needy.budget_months))
            dc_off_in = np.asarray(
                person("dc_medicaid_ltss_spenddown_budget_start_offset", period),
                dtype=np.int64,
            )
            dc_sim = getattr(person, "simulation", None)
            dc_set_h = (
                person.get_holder("medicaid_ltss_setting")
                if dc_sim is not None
                else None
            )
            dc_set_in_ps = (
                set(dc_set_h.get_input_periods(branch_name=branch_name))
                if dc_set_h is not None
                else set()
            )
            dc_exp_h = (
                person.get_holder("medicaid_ltss_medically_needy_expenses")
                if dc_sim is not None
                else None
            )
            dc_exp_in_ps = (
                set(dc_exp_h.get_input_periods(branch_name=branch_name))
                if dc_exp_h is not None
                else set()
            )
            # Determine fixed 6-month budget cycle offset (0..dc_mos-1) per row
            # without rolling forward across budget boundaries. Count total
            # contiguous institutional months back and honor any explicit prior
            # budget-start anchor within the contiguous span so month 6 starts
            # a fresh cycle (6 % 6 = 0) while an explicit July start=0 carries
            # cleanly into August as offset=1.
            dc_total_cont = np.zeros(person.count, dtype=np.int64)
            dc_anchor_back = np.full(person.count, -1, dtype=np.int64)
            still_cont = np.ones(person.count, dtype=bool)
            dc_max_scan = 0
            if dc_set_in_ps:
                earliest_set = min(p_s.start for p_s in dc_set_in_ps)
                dc_max_scan = max(
                    0,
                    (period.start.year - earliest_set.year) * 12
                    + (period.start.month - earliest_set.month),
                )
            for back in range(1, dc_max_scan + 1):
                if not np.any(still_cont):
                    break
                pm = period.offset(-back, "month")
                if not any(pp.contains(pm) for pp in dc_set_in_ps):
                    break
                pm_set = person("medicaid_ltss_setting", pm)
                pm_inst = pm_set == pm_set.possible_values.INSTITUTIONAL
                still_cont = still_cont & pm_inst
                dc_total_cont = np.where(still_cont, back, dc_total_cont)
                pm_off = np.asarray(
                    person("dc_medicaid_ltss_spenddown_budget_start_offset", pm),
                    dtype=np.int64,
                )
                has_anchor = (
                    still_cont
                    & (dc_anchor_back < 0)
                    & (pm_off >= 0)
                    & (pm_off < dc_mos)
                )
                dc_anchor_back = np.where(has_anchor, back + pm_off, dc_anchor_back)
            dc_auto_off = np.where(
                dc_anchor_back >= 0,
                dc_anchor_back % dc_mos,
                dc_total_cont % dc_mos,
            )
            dc_start_off = np.where(
                (dc_off_in >= 0) & (dc_off_in < dc_mos), dc_off_in, dc_auto_off
            )

            def _dc_couple_or_ind_ci(pm_p, pm_abd_ci, pm_comps):
                dc_mu_2 = dc_is_couple & (person.marital_unit.nb_persons() == 2)
                if not np.any(dc_mu_2):
                    return pm_abd_ci
                pm_ssi_ex = parameters(pm_p).gov.ssa.ssi.income.exclusions
                pm_comb_un, pm_nb_bar, pm_comb_ea, pm_irwe, pm_bwe = pm_comps
                pm_comb_nb = np.asarray(
                    person.marital_unit.sum(pm_nb_bar), dtype=np.float64
                )
                pm_gen_u = np.minimum(
                    np.maximum(pm_comb_un - pm_comb_nb, 0.0),
                    float(pm_ssi_ex.general),
                )
                pm_rem_gen = np.maximum(float(pm_ssi_ex.general) - pm_gen_u, 0.0)
                pm_comb_irwe = np.asarray(
                    person.marital_unit.sum(pm_irwe), dtype=np.float64
                )
                pm_comb_bwe = np.asarray(
                    person.marital_unit.sum(pm_bwe), dtype=np.float64
                )
                pm_comb_ce = np.maximum(
                    np.maximum(
                        pm_comb_ea
                        - pm_rem_gen
                        - float(pm_ssi_ex.earned)
                        - pm_comb_irwe,
                        0.0,
                    )
                    * (1.0 - float(pm_ssi_ex.earned_share))
                    - pm_comb_bwe,
                    0.0,
                )
                pm_couple_ci = np.maximum(pm_comb_un - pm_gen_u, 0.0) + pm_comb_ce
                pm_ov = (
                    np.asarray(
                        person("medicaid_ltss_countable_income_override", pm_p),
                        dtype=np.float64,
                    )
                    >= 0.0
                )
                pm_ci_mk = np.asarray(
                    person("medicaid_ltss_countable_income_explicit_marker", pm_p),
                    dtype=bool,
                )
                pm_any_ov = np.asarray(
                    person.marital_unit.any(pm_ov | pm_ci_mk), dtype=bool
                )
                return np.where(
                    dc_mu_2,
                    np.where(
                        pm_any_ov,
                        np.asarray(
                            person.marital_unit.sum(pm_abd_ci), dtype=np.float64
                        ),
                        pm_couple_ci,
                    ),
                    pm_abd_ci,
                )

            _, _, _, _, dc_cur_comps = _abd_mn_month_balance(
                period, return_components=True
            )
            dc_cur_ci64 = _dc_couple_or_ind_ci(period, cur_abd_mn_ci, dc_cur_comps)
            dc_cur_exp64 = np.where(
                dc_is_couple & (person.marital_unit.nb_persons() == 2),
                np.asarray(person.marital_unit.sum(cur_mn_exp64), dtype=np.float64),
                cur_mn_exp64,
            )
            dc_cur_coc64 = np.where(
                dc_is_couple & (person.marital_unit.nb_persons() == 2),
                np.asarray(person.marital_unit.sum(dc_coc64), dtype=np.float64),
                dc_coc64,
            )
            # Accumulate prior months within each row's 6-month budget window
            # (counting each prior month's one-time bill once) and project
            # remaining months using each month's own period-dated MNIL.
            # Under CMS-approved SPA DC-22-0014 p. 10, same-room couples
            # (assistance_unit_size == 2) elect whichever treatment is more
            # advantageous — combined couple spenddown OR separate individual
            # spenddown.
            dc_prior_excess64 = np.zeros(person.count, dtype=np.float64)
            dc_prior_coc64 = np.zeros(person.count, dtype=np.float64)
            dc_prior_bills64 = np.zeros(person.count, dtype=np.float64)
            dc_prior_ind_excess64 = np.zeros(person.count, dtype=np.float64)
            dc_prior_ind_coc64 = np.zeros(person.count, dtype=np.float64)
            dc_prior_ind_bills64 = np.zeros(person.count, dtype=np.float64)
            max_back = int(np.max(dc_start_off)) if person.count else 0
            for back in range(1, max_back + 1):
                in_win = dc_start_off >= back
                if not np.any(in_win):
                    continue
                pm = period.offset(-back, "month")
                _, pm_abd_ci, pm_coc, pm_exp, pm_comps = _abd_mn_month_balance(
                    pm, return_components=True
                )
                pm_hosp = np.asarray(
                    person("medicaid_ltss_is_hospital_inpatient", pm), dtype=bool
                )
                pm_coc_eff = np.where(pm_hosp, 0.0, pm_coc)
                pm_exp_eff = (
                    pm_exp
                    if pm in dc_exp_in_ps
                    else np.zeros(person.count, dtype=np.float64)
                )
                pm_ci_eff = _dc_couple_or_ind_ci(pm, pm_abd_ci, pm_comps)
                pm_coc_grp = np.where(
                    dc_is_couple & (person.marital_unit.nb_persons() == 2),
                    np.asarray(person.marital_unit.sum(pm_coc_eff), dtype=np.float64),
                    pm_coc_eff,
                )
                pm_exp_grp = np.where(
                    dc_is_couple & (person.marital_unit.nb_persons() == 2),
                    np.asarray(person.marital_unit.sum(pm_exp_eff), dtype=np.float64),
                    pm_exp_eff,
                )
                pm_p_dc = parameters(
                    pm
                ).gov.hhs.medicaid.eligibility.long_term_care.financial.dc
                pm_mnil_ind = float(pm_p_dc.medically_needy.income_level.individual)
                pm_mnil = np.where(
                    dc_is_couple,
                    float(pm_p_dc.medically_needy.income_level.couple),
                    pm_mnil_ind,
                )
                dc_prior_excess64 = np.where(
                    in_win,
                    dc_prior_excess64 + np.maximum(pm_ci_eff - pm_mnil, 0.0),
                    dc_prior_excess64,
                )
                dc_prior_coc64 = np.where(
                    in_win, dc_prior_coc64 + pm_coc_grp, dc_prior_coc64
                )
                dc_prior_bills64 = np.where(
                    in_win, dc_prior_bills64 + pm_exp_grp, dc_prior_bills64
                )
                dc_prior_ind_excess64 = np.where(
                    in_win,
                    dc_prior_ind_excess64 + np.maximum(pm_abd_ci - pm_mnil_ind, 0.0),
                    dc_prior_ind_excess64,
                )
                dc_prior_ind_coc64 = np.where(
                    in_win, dc_prior_ind_coc64 + pm_coc_eff, dc_prior_ind_coc64
                )
                dc_prior_ind_bills64 = np.where(
                    in_win, dc_prior_ind_bills64 + pm_exp_eff, dc_prior_ind_bills64
                )
            dc_rem_mos = (dc_mos - dc_start_off).astype(np.float64)
            dc_rem_excess64 = np.zeros(person.count, dtype=np.float64)
            dc_rem_ind_excess64 = np.zeros(person.count, dtype=np.float64)
            for fwd in range(dc_mos):
                in_rem = (dc_mos - dc_start_off) > fwd
                if not np.any(in_rem):
                    continue
                pf = period.offset(fwd, "month") if fwd > 0 else period
                pf_p_dc = parameters(
                    pf
                ).gov.hhs.medicaid.eligibility.long_term_care.financial.dc
                pf_mnil_ind = float(pf_p_dc.medically_needy.income_level.individual)
                pf_mnil = np.where(
                    dc_is_couple,
                    float(pf_p_dc.medically_needy.income_level.couple),
                    pf_mnil_ind,
                )
                dc_rem_excess64 = np.where(
                    in_rem,
                    dc_rem_excess64 + np.maximum(dc_cur_ci64 - pf_mnil, 0.0),
                    dc_rem_excess64,
                )
                dc_rem_ind_excess64 = np.where(
                    in_rem,
                    dc_rem_ind_excess64 + np.maximum(cur_abd_mn_ci - pf_mnil_ind, 0.0),
                    dc_rem_ind_excess64,
                )
            dc_cur_exp_once64 = np.where(
                period in dc_exp_in_ps,
                dc_cur_exp64,
                0.0,
            )
            dc_cur_ind_exp_once64 = np.where(
                period in dc_exp_in_ps,
                cur_mn_exp64,
                0.0,
            )
            dc_6mo_excess64 = dc_prior_excess64 + dc_rem_excess64
            dc_6mo_offset64 = (
                dc_prior_coc64
                + dc_rem_mos * dc_cur_coc64
                + dc_prior_bills64
                + dc_cur_exp_once64
            )
            dc_combined_ok = np.round(dc_6mo_excess64, 6) <= np.round(
                dc_6mo_offset64, 6
            )
            dc_ind_6mo_excess64 = dc_prior_ind_excess64 + dc_rem_ind_excess64
            dc_ind_6mo_offset64 = (
                dc_prior_ind_coc64
                + dc_rem_mos * dc_coc64
                + dc_prior_ind_bills64
                + dc_cur_ind_exp_once64
            )
            dc_separate_ok = np.round(dc_ind_6mo_excess64, 6) <= np.round(
                dc_ind_6mo_offset64, 6
            )
            # CMS-approved SPA DC-22-0014 p. 10: same-room couples make ONE
            # coherent election for counting income AND resources together
            # (combined OR separate, whichever is more advantageous to the
            # couple) — never mixing combined income with separate resources.
            dc_mu_couple = (
                (state == states.DC)
                & (setting == settings.INSTITUTIONAL)
                & dc_is_couple
                & (person.marital_unit.nb_persons() == 2)
                & (
                    ~np.asarray(
                        person("medicaid_ltss_has_community_spouse", period), dtype=bool
                    )
                )
            )
            dc_final_couple_ok = dc_combined_ok | dc_separate_ok
            if np.any(dc_mu_couple):
                dc_ind_r_f32 = np.asarray(
                    max_(
                        person("medicaid_ltss_individual_countable_resources", period),
                        0,
                    ),
                    dtype=np.float32,
                )
                dc_ind_r_res = np.asarray(
                    person(
                        "medicaid_ltss_individual_countable_resources_precision_residual",
                        period,
                    ),
                    dtype=np.float32,
                )
                dc_ind_r64 = np.where(
                    dc_ind_r_res != 0.0,
                    dc_ind_r_f32.astype(np.float64) + dc_ind_r_res.astype(np.float64),
                    _recover_cents(dc_ind_r_f32),
                )
                dc_cr_cents = person("medicaid_ltss_countable_resources_cents", period)
                dc_cr_f32 = np.asarray(
                    max_(person("medicaid_ltss_countable_resources", period), 0),
                    dtype=np.float32,
                )
                dc_cr_res = np.asarray(
                    person(
                        "medicaid_ltss_countable_resources_precision_residual", period
                    ),
                    dtype=np.float32,
                )
                dc_agg_r64 = np.where(
                    dc_cr_cents >= 0,
                    dc_cr_cents.astype(np.float64) / 100.0,
                    np.where(
                        dc_cr_res != 0.0,
                        dc_cr_f32.astype(np.float64) + dc_cr_res.astype(np.float64),
                        _recover_cents(dc_cr_f32),
                    ),
                )
                dc_cr_row_exp = _row_explicit_input_in_sim(
                    person,
                    period,
                    "medicaid_ltss_countable_resources",
                    branch_name=branch_name,
                )
                dc_ind_row_exp = _row_explicit_input_in_sim(
                    person,
                    period,
                    "medicaid_ltss_individual_countable_resources",
                    branch_name=branch_name,
                )
                dc_mu_has_ind_r = np.asarray(
                    person.marital_unit.any(dc_ind_row_exp | (dc_ind_r64 > 0.0)),
                    dtype=bool,
                )
                dc_mu_has_agg_r = np.asarray(
                    person.marital_unit.any(dc_cr_row_exp | (dc_cr_cents >= 0)),
                    dtype=bool,
                )
                dc_mu_max_agg_r64 = np.asarray(
                    person.marital_unit.max(
                        np.where(dc_cr_row_exp | (dc_cr_cents >= 0), dc_agg_r64, 0.0)
                    ),
                    dtype=np.float64,
                )
                dc_ind_res_eff64 = np.where(
                    dc_mu_has_ind_r,
                    dc_ind_r64,
                    np.where(dc_mu_has_agg_r, dc_mu_max_agg_r64, dc_ind_r64),
                )
                dc_cpl_res_eff64 = np.where(
                    dc_mu_has_ind_r,
                    np.asarray(person.marital_unit.sum(dc_ind_r64), dtype=np.float64),
                    np.where(
                        dc_mu_has_agg_r,
                        dc_mu_max_agg_r64,
                        np.asarray(
                            person.marital_unit.sum(dc_ind_r64), dtype=np.float64
                        ),
                    ),
                )
                dc_ssi_ex = (
                    (person("medicaid_ltss_ssi_income", period) > 0)
                    | receives_ssi_for_period(person, period, branch_name=branch_name)
                    | np.asarray(
                        person("medicaid_ltss_has_section_1619b_ssi_status", period),
                        dtype=bool,
                    )
                )
                dc_comb_res_ok = dc_ssi_ex | (
                    np.round(dc_cpl_res_eff64, 6)
                    <= np.round(float(p.dc.resources.couple), 6)
                )
                dc_sep_res_ok = dc_ssi_ex | (
                    np.round(dc_ind_res_eff64, 6)
                    <= np.round(float(p.dc.resources.individual), 6)
                )
                # Batch 16 R6 P1 #5 (CMS-approved SPA DC-22-0014 p. 10):
                # Same-room couples make ONE coherent couple-level election
                # (combined vs separate) shared identically across Special
                # Income, Medically Needy, AND the Resource gate so income and
                # resource eligibility can never come from opposite elections.
                dc_si_lim64 = _recover_cents(
                    person("medicaid_ltss_special_income_limit", period)
                )
                dc_ind_ci_si64 = _recover_cents(
                    person("medicaid_ltss_individual_countable_income", period)
                )
                dc_comb_ci_si64 = np.asarray(
                    person.marital_unit.sum(dc_ind_ci_si64), dtype=np.float64
                )
                dc_si_comb_ok = dc_ssi_ex | (
                    np.round(dc_comb_ci_si64, 6) <= np.round(dc_si_lim64, 6)
                )
                dc_si_sep_ok = dc_ssi_ex | (
                    np.round(dc_ind_ci_si64, 6) <= np.round(dc_si_lim64, 6)
                )
                dc_eff_comb_inc_ok = dc_si_comb_ok | dc_combined_ok | dc_ssi_ex
                dc_eff_sep_inc_ok = dc_si_sep_ok | dc_separate_ok | dc_ssi_ex
                dc_comb_both_ok = dc_eff_comb_inc_ok & dc_comb_res_ok
                dc_sep_both_ok = dc_eff_sep_inc_ok & dc_sep_res_ok
                dc_comb_cnt = np.asarray(
                    person.marital_unit.sum(dc_comb_both_ok), dtype=np.int64
                )
                dc_sep_cnt = np.asarray(
                    person.marital_unit.sum(dc_sep_both_ok), dtype=np.int64
                )
                dc_elect_comb = (dc_comb_cnt > dc_sep_cnt) | (
                    (dc_comb_cnt == dc_sep_cnt) & (dc_comb_cnt > 0)
                )
                dc_final_couple_ok = np.where(
                    dc_mu_couple,
                    np.where(dc_elect_comb, dc_eff_comb_inc_ok, dc_eff_sep_inc_ok),
                    dc_final_couple_ok,
                )
                dc_special_income_couple_override_mask = dc_mu_couple
                dc_special_income_couple_ok = np.where(
                    dc_elect_comb, dc_eff_comb_inc_ok, dc_eff_sep_inc_ok
                )
            dc_institutional_mn_eligible = (
                (state == states.DC)
                & (setting == settings.INSTITUTIONAL)
                & np.where(dc_is_couple, dc_final_couple_ok, dc_combined_ok)
            )
        # Maryland (COMAR 10.09.24.07G(1)/J(26), .10B, .10D(2)(f), .10D(6),
        # .10-1C(3)(b), Md. Health-General § 15-122.3, SPA MD-16-0003,
        # Transmittal No. 312, Maryland Coverage Group Guide p. 9, Maryland
        # Medicaid Manual §§ 1000.2, 1000.6, 1000.8):
        # applies the .10D(6) L98 available-income test (including D(2)(f)
        # allowable medical deductions) to BOTH categorically needy and
        # medically needy institutional LTSS applicants. COMAR 10.09.24.10D(8)
        # spend-down (L99) covers non-LTSS State Plan services only and excludes
        # institutional LTC facility cost of care.
        md_inst_active = (
            (state == states.MD)
            & (setting == settings.INSTITUTIONAL)
            & (
                (pathway == pathways.SPECIAL_INCOME)
                | (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
            )
        )
        if np.any(md_inst_active):
            import calendar
            from policyengine_us.tools.ltss_mn_inputs import _is_reformed_in_tbs

            md_sim = getattr(person, "simulation", None)
            md_tbs = md_sim.tax_benefit_system if md_sim is not None else None
            md_ci_h = (
                person.get_holder("medicaid_ltss_countable_income")
                if md_sim is not None
                else None
            )
            md_ind_ci_h = (
                person.get_holder("medicaid_ltss_individual_countable_income")
                if md_sim is not None
                else None
            )
            md_ci_mk_h = (
                person.get_holder("medicaid_ltss_countable_income_explicit_marker")
                if md_sim is not None
                else None
            )
            md_ind_ci_mk_h = (
                person.get_holder(
                    "medicaid_ltss_individual_countable_income_explicit_marker"
                )
                if md_sim is not None
                else None
            )
            md_mmmna_h = (
                person.get_holder("medicaid_ltss_mmmna") if md_sim is not None else None
            )

            def _md_mmmna_exact64(target_p):
                t_p_fed = parameters(
                    target_p
                ).gov.hhs.medicaid.eligibility.long_term_care.financial.federal
                t_mmmna_direct = md_mmmna_h is not None and target_p in (
                    set(md_mmmna_h.get_input_periods(branch_name=branch_name))
                    & set(md_mmmna_h.get_known_periods(branch_name=branch_name))
                )
                t_mmmna_abol = is_var_inactive(
                    md_sim, parameters, target_p, "medicaid_ltss_mmmna"
                )
                t_mmmna_reformed64 = eval_reformed_sparse_var_core(
                    person,
                    target_p,
                    parameters,
                    "medicaid_ltss_mmmna",
                    branch_name=branch_name,
                )
                t_min_m = float(t_p_fed.mmmna.minimum)
                t_max_m = float(t_p_fed.mmmna.maximum)
                t_sh_r = float(t_p_fed.mmmna.shelter_threshold_rate)
                t_sh64 = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_community_spouse_shelter_expenses", target_p
                        ),
                        0,
                    )
                )
                t_modeled = np.minimum(
                    t_min_m + np.maximum(t_sh64 - t_min_m * t_sh_r, 0.0),
                    t_max_m,
                )
                t_ov = person("medicaid_ltss_mmmna_override", target_p)
                t_ov_res = person(
                    "medicaid_ltss_mmmna_override_precision_residual", target_p
                )
                t_dir_res = person("medicaid_ltss_mmmna_precision_residual", target_p)
                if t_mmmna_abol:
                    return np.zeros_like(t_modeled, dtype=np.float64)
                if t_mmmna_reformed64 is not None:
                    return np.maximum(t_mmmna_reformed64, 0.0)
                if t_mmmna_direct:
                    t_val32 = np.asarray(
                        person("medicaid_ltss_mmmna", target_p), dtype=np.float32
                    )
                    t_res_ok = (
                        t_mmmna_direct
                        & (t_dir_res != 0)
                        & (
                            np.abs(np.asarray(t_dir_res, dtype=np.float64))
                            <= 16.0 * np.spacing(np.abs(t_val32)).astype(np.float64)
                        )
                    )
                    return np.maximum(
                        np.where(
                            t_res_ok,
                            _with_residual64(t_val32, t_dir_res),
                            _recover_cents(t_val32),
                        ),
                        0.0,
                    )
                return np.where(
                    t_ov >= 0,
                    np.maximum(_with_residual64(t_ov, t_ov_res), 0.0),
                    t_modeled,
                )

            def _md_has_ci_override_at(target_p):
                t_ci_abol = is_var_inactive(
                    md_sim, parameters, target_p, "medicaid_ltss_countable_income"
                )
                t_ind_abol = is_var_inactive(
                    md_sim,
                    parameters,
                    target_p,
                    "medicaid_ltss_individual_countable_income",
                )
                t_ci_ref = (
                    _is_reformed_in_tbs(
                        md_tbs, "medicaid_ltss_countable_income", target_p
                    )
                    if md_tbs is not None
                    else False
                )
                t_ci_direct = md_ci_h is not None and target_p in (
                    set(md_ci_h.get_input_periods(branch_name=branch_name))
                    & set(md_ci_h.get_known_periods(branch_name=branch_name))
                )
                t_ind_direct = md_ind_ci_h is not None and target_p in (
                    set(md_ind_ci_h.get_input_periods(branch_name=branch_name))
                    & set(md_ind_ci_h.get_known_periods(branch_name=branch_name))
                )
                t_ci_mk_in = md_ci_mk_h is not None and target_p in (
                    set(md_ci_mk_h.get_input_periods(branch_name=branch_name))
                    & set(md_ci_mk_h.get_known_periods(branch_name=branch_name))
                )
                t_ind_mk_in = md_ind_ci_mk_h is not None and target_p in (
                    set(md_ind_ci_mk_h.get_input_periods(branch_name=branch_name))
                    & set(md_ind_ci_mk_h.get_known_periods(branch_name=branch_name))
                )
                t_ci_row = (
                    np.asarray(
                        person(
                            "medicaid_ltss_countable_income_explicit_marker", target_p
                        ),
                        dtype=bool,
                    )
                    if t_ci_mk_in
                    else t_ci_direct
                )
                t_ind_row = (
                    np.asarray(
                        person(
                            "medicaid_ltss_individual_countable_income_explicit_marker",
                            target_p,
                        ),
                        dtype=bool,
                    )
                    if t_ind_mk_in
                    else t_ind_direct
                )
                # When aggregate countable_income is reformed, any shadowed direct
                # or override individual_countable_income does NOT win and must
                # NOT suppress Maryland bank-interest or irregular exclusions.
                t_ci_ov = (
                    person("medicaid_ltss_countable_income_override", target_p) >= 0
                ) & (not t_ci_abol)
                t_ind_ov = (
                    person(
                        "medicaid_ltss_individual_countable_income_override", target_p
                    )
                    >= 0
                ) & (not t_ind_abol)
                return (
                    t_ci_ov
                    | (t_ci_row & (not t_ci_abol))
                    | ((not t_ci_ref) & (t_ind_ov | (t_ind_row & (not t_ind_abol))))
                )

            md_bn_w = (
                getattr(md_sim, "branch_name", "default")
                if md_sim is not None
                else "default"
            )
            init_h_w = (
                person.get_holder("medicaid_ltss_is_initial_eligibility_determination")
                if md_sim is not None
                else None
            )
            init_mk_h_w = (
                person.get_holder(
                    "medicaid_ltss_is_initial_eligibility_determination_explicit_marker"
                )
                if md_sim is not None
                and "medicaid_ltss_is_initial_eligibility_determination_explicit_marker"
                in md_sim.tax_benefit_system.variables
                else None
            )
            init_in_ps = (
                set(init_h_w.get_input_periods(branch_name=md_bn_w))
                if init_h_w is not None
                else set()
            )
            init_mk_in_ps = (
                set(init_mk_h_w.get_input_periods(branch_name=md_bn_w))
                if init_mk_h_w is not None
                else set()
            )

            def _md_explicit_init_true(p_check):
                if p_check not in init_in_ps:
                    return np.zeros(person.count, dtype=bool)
                v_init = np.asarray(
                    person(
                        "medicaid_ltss_is_initial_eligibility_determination", p_check
                    ),
                    dtype=bool,
                )
                if p_check in init_mk_in_ps:
                    m_init = np.asarray(
                        person(
                            "medicaid_ltss_is_initial_eligibility_determination_explicit_marker",
                            p_check,
                        ),
                        dtype=bool,
                    )
                    return v_init & m_init
                return v_init

            md_is_init_cur = _md_explicit_init_true(period)
            md_win_back = np.zeros(person.count, dtype=np.int32)
            # Restrict historical lookback strictly to Maryland active rows so
            # unrelated state rows (e.g. LA/WV) never trigger historical scans.
            md_need_scan = md_inst_active & (~md_is_init_cur)
            if np.any(md_need_scan) and md_sim is not None:
                set_h_w = person.get_holder("medicaid_ltss_setting")
                earliest_p = period
                for hh_w in (init_h_w, set_h_w):
                    if hh_w is None:
                        continue
                    for kp_w in hh_w.get_input_periods(branch_name=md_bn_w):
                        if kp_w.start < earliest_p.start:
                            earliest_p = kp_w
                max_span_m = (period.start.year - earliest_p.start.year) * 12 + (
                    period.start.month - earliest_p.start.month
                )
                if max_span_m > 0:
                    md_active_scan = md_need_scan.copy()
                    md_elapsed = np.zeros(person.count, dtype=np.int32)
                    for back in range(1, max_span_m + 1):
                        if not np.any(md_active_scan):
                            break
                        bp = period.offset(-back, "month")
                        bp_inst = (
                            person("medicaid_ltss_setting", bp)
                            == settings.INSTITUTIONAL
                        )
                        md_active_scan = md_active_scan & bp_inst
                        if not np.any(md_active_scan):
                            break
                        md_elapsed = np.where(md_active_scan, back, md_elapsed)
                        hit_init = md_active_scan & _md_explicit_init_true(bp)
                        md_active_scan = md_active_scan & (~hit_init)
                    md_win_back = np.where(md_need_scan, md_elapsed % 6, 0)

            def _md_month_avail_and_proj(target_p, use_cur_vals=False):
                if use_cur_vals:
                    t_gross = cur_wi_gross_ci
                    t_coc = cur_coc64
                    t_exp = cur_mn_exp64
                    t_pw = pathway
                else:
                    _, _, t_coc, t_exp, t_gross = _abd_mn_month_balance(target_p)
                    t_pw = person("medicaid_ltss_financial_pathway", target_p)
                t_p_md = parameters(
                    target_p
                ).gov.hhs.medicaid.eligibility.long_term_care.financial.md
                t_pna_std = float(t_p_md.medically_needy.personal_needs_allowance)
                t_mnil = float(t_p_md.medically_needy.income_level)
                t_pna_base = np.maximum(
                    t_pna_std,
                    np.minimum(
                        _recover_cents(
                            max_(
                                person(
                                    "md_medicaid_ltss_icf_iid_therapeutic_work_pna",
                                    target_p,
                                ),
                                0,
                            )
                        ),
                        t_mnil,
                    ),
                )
                t_g_cap = float(t_p_md.medically_needy.guardianship_fee_cap)
                t_g_1 = _recover_cents(
                    max_(person("md_medicaid_ltss_guardianship_pna_addon", target_p), 0)
                )
                t_g_2 = _recover_cents(
                    max_(
                        person("md_medicaid_ltss_second_guardian_pna_addon", target_p),
                        0,
                    )
                )
                t_guard = np.where(t_g_1 > 0, t_g_cap, 0.0) + np.where(
                    person("md_medicaid_ltss_has_two_distinct_guardians", target_p)
                    & (t_g_2 > 0),
                    t_g_cap,
                    0.0,
                )
                t_has_cs = person("medicaid_ltss_has_community_spouse", target_p)
                t_cs_inc_raw = _recover_cents(
                    person("medicaid_ltss_community_spouse_countable_income", target_p)
                )
                # Use exact float64 shelter-formula MMMNA for EVERY month in
                # Maryland's 6-month budget (not float32 public MMMNA).
                t_mmmna = _md_mmmna_exact64(target_p)
                t_ord_gap = np.where(
                    t_has_cs & (t_cs_inc_raw >= 0),
                    np.maximum(t_mmmna - t_cs_inc_raw, 0.0),
                    0.0,
                )
                t_court = np.where(
                    t_has_cs,
                    _recover_cents(
                        max_(
                            person(
                                "md_medicaid_ltss_court_ordered_spousal_support",
                                target_p,
                            ),
                            0,
                        )
                    ),
                    0.0,
                )
                t_made_avail = _recover_cents(
                    max_(
                        person(
                            "md_medicaid_ltss_income_made_available_to_spouse", target_p
                        ),
                        0,
                    )
                )
                t_csma = np.where(
                    t_has_cs,
                    np.minimum(np.maximum(t_ord_gap, t_court), t_made_avail),
                    0.0,
                )
                t_fam = _recover_cents(
                    max_(person("md_medicaid_ltss_family_allowance", target_p), 0)
                )
                t_res_m = np.where(
                    (~t_has_cs) & (t_fam <= 0.0),
                    np.minimum(
                        _recover_cents(
                            max_(
                                person(
                                    "md_medicaid_ltss_residential_maintenance_allowance",
                                    target_p,
                                ),
                                0,
                            )
                        ),
                        t_mnil,
                    ),
                    0.0,
                )
                t_d2f_exp = (
                    np.zeros(person.count, dtype=np.float64)
                    if is_var_inactive(
                        md_sim,
                        parameters,
                        target_p,
                        "md_medicaid_ltss_d2f_medical_expenses",
                    )
                    else _with_residual64(
                        max_(
                            person("md_medicaid_ltss_d2f_medical_expenses", target_p),
                            0,
                        ),
                        person(
                            "md_medicaid_ltss_d2f_medical_expenses_precision_residual",
                            target_p,
                        ),
                    )
                )
                t_has_ov = _md_has_ci_override_at(target_p)
                t_interest = np.where(
                    t_has_ov,
                    0.0,
                    np.minimum(
                        _recover_cents(
                            max_(
                                person(
                                    "md_medicaid_ltss_excluded_bank_interest", target_p
                                ),
                                0,
                            )
                        ),
                        t_gross,
                    ),
                )
                t_is_hosp = person("medicaid_ltss_is_hospital_inpatient", target_p)
                t_coc_explicit = person(
                    "medicaid_ltss_cost_of_care_explicit_marker", target_p
                )
                t_coc_has_calc = _has_active_calculation(
                    "medicaid_ltss_cost_of_care", target_p
                ) or (
                    _is_reformed_in_tbs(md_tbs, "medicaid_ltss_cost_of_care", target_p)
                    if md_tbs is not None
                    else False
                )
                t_proj_coc = np.where(t_is_hosp, 0.0, t_coc)
                return (
                    t_gross,
                    t_interest,
                    t_pna_base,
                    t_guard,
                    t_csma,
                    t_fam,
                    t_res_m,
                    t_d2f_exp,
                    t_has_ov,
                    t_pw,
                    t_proj_coc,
                    t_exp,
                    t_is_hosp,
                    t_coc_explicit,
                    t_coc_has_calc,
                )

            def _md_infreq_excl_at(
                target_p, win_start_offset, t_gross, t_interest, t_pw, t_has_ov
            ):
                t_u_cap = float(
                    parameters(
                        target_p
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.infrequent_irregular_unearned_six_month_cap
                )
                t_e_cap = float(
                    parameters(
                        target_p
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.infrequent_irregular_earned_quarterly_cap
                )
                t_u_used = np.zeros_like(t_gross, dtype=np.float64)
                t_e_used = np.zeros_like(t_gross, dtype=np.float64)
                max_b = int(np.max(win_start_offset)) if win_start_offset.size else 0
                for back in range(max_b, 0, -1):
                    in_win = win_start_offset >= back
                    if not np.any(in_win):
                        continue
                    pp = target_p.offset(-back, "month")
                    pp_ov = _md_has_ci_override_at(pp)
                    pp_mn = (
                        person("medicaid_ltss_financial_pathway", pp)
                        == pathways.INSTITUTIONAL_MEDICALLY_NEEDY
                    )
                    pp_u_raw = np.where(
                        pp_mn & (~pp_ov),
                        _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_infrequent_or_irregular_unearned_income",
                                    pp,
                                ),
                                0,
                            )
                        ),
                        0.0,
                    )
                    pp_u_cap = float(
                        parameters(
                            pp
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.infrequent_irregular_unearned_six_month_cap
                    )
                    t_u_used = np.where(
                        in_win,
                        t_u_used
                        + np.minimum(pp_u_raw, np.maximum(pp_u_cap - t_u_used, 0.0)),
                        t_u_used,
                    )
                t_q_start = ((target_p.start.month - 1) // 3) * 3 + 1
                for pm in range(t_q_start, target_p.start.month):
                    pp = target_p.offset(pm - target_p.start.month, "month")
                    pp_ov = _md_has_ci_override_at(pp)
                    pp_mn = (
                        person("medicaid_ltss_financial_pathway", pp)
                        == pathways.INSTITUTIONAL_MEDICALLY_NEEDY
                    )
                    pp_e_raw = np.where(
                        pp_mn & (~pp_ov),
                        _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_infrequent_or_irregular_earned_income",
                                    pp,
                                ),
                                0,
                            )
                        ),
                        0.0,
                    )
                    pp_e_cap = float(
                        parameters(
                            pp
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.infrequent_irregular_earned_quarterly_cap
                    )
                    t_e_used = t_e_used + np.minimum(
                        pp_e_raw, np.maximum(pp_e_cap - t_e_used, 0.0)
                    )
                t_u_raw = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_infrequent_or_irregular_unearned_income",
                            target_p,
                        ),
                        0,
                    )
                )
                t_e_raw = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_infrequent_or_irregular_earned_income",
                            target_p,
                        ),
                        0,
                    )
                )
                return np.where(
                    (t_pw == pathways.INSTITUTIONAL_MEDICALLY_NEEDY) & ~t_has_ov,
                    np.minimum(
                        np.minimum(t_u_raw, np.maximum(t_u_cap - t_u_used, 0.0))
                        + np.minimum(t_e_raw, np.maximum(t_e_cap - t_e_used, 0.0)),
                        np.maximum(t_gross - t_interest, 0.0),
                    ),
                    0.0,
                )

            (
                md_gross_cur,
                md_interest,
                md_pna_base,
                md_guard,
                md_csma,
                md_fam_allow,
                md_res_maint,
                md_d2f_cur,
                md_has_ci_ov,
                _,
                md_proj_coc_cur,
                _,
                md_is_hosp_cur,
                cur_coc_expl,
                cur_coc_has_calc,
            ) = _md_month_avail_and_proj(period, use_cur_vals=True)
            md_infreq_excl = _md_infreq_excl_at(
                period, md_win_back, md_gross_cur, md_interest, pathway, md_has_ci_ov
            )
            # COMAR 10.09.24.10D(2)(f) & D(6): deduct allowable D(2)(f) medical
            # expenses (Medicare/health insurance premiums, deductibles,
            # coinsurance; non-covered necessary services) BEFORE testing
            # available income against projected cost of care under D(6).
            md_avail_pre_spenddown = np.maximum(
                md_gross_cur
                - md_interest
                - md_infreq_excl
                - md_pna_base
                - md_guard
                - md_csma
                - md_fam_allow
                - md_res_maint
                - md_d2f_cur,
                0.0,
            )
            md_d6_ok = md_inst_active & (
                np.round(md_avail_pre_spenddown, 6) <= np.round(md_proj_coc_cur, 6)
            )
            # COMAR 10.09.24.10D(6)-(8), Maryland Coverage Group Guide p. 9
            # (L98 vs L99), and Maryland Medicaid Manual §§ 1000.4-1000.8:
            # Institutional LTSS cost-of-care coverage (L98) requires available
            # income after D(2) disregards (including D(2)(f) medical expenses)
            # <= projected cost of care. When available income exceeds facility
            # cost of care, Maryland's L99 spend-down group (D(8)) covers only
            # other non-LTC medical services and explicitly does NOT cover cost
            # of care in the long-term care facility, so it does not pass this
            # institutional LTSS screen.
            md_available_ok = md_d6_ok
            md_institutional_mn_eligible = (
                pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY
            ) & md_available_ok
        else:
            md_available_ok = np.zeros_like(va_institutional_mn_eligible, dtype=bool)
            md_institutional_mn_eligible = np.zeros_like(
                va_institutional_mn_eligible, dtype=bool
            )

        ct_special_strict_ok = np.ones_like(special_income_eligible, dtype=bool)
        if np.any((state == states.CT) & (pathway == pathways.SPECIAL_INCOME)):
            from policyengine_us.tools.ltss_mn_inputs import (
                compute_ct_same_room_budgets64,
            )

            ct_sp_b = compute_ct_same_room_budgets64(person, period, parameters)
            ct_special_strict_ok = np.where(
                ct_sp_b["ct_is_couple"] & ~ct_sp_b["ct_choose_ind"],
                ct_sp_b["ct_cpl_special"],
                ct_sp_b["ct_ind_special"],
            )

        special_income_eligible = np.where(
            state == states.MD,
            special_income_eligible & md_available_ok,
            np.where(
                state == states.CT,
                ct_special_strict_ok,
                np.where(
                    state == states.ME,
                    me_special_eligible_ok,
                    np.where(
                        state == states.HI,
                        hi_ocn_ok,
                        np.where(
                            state == states.VT,
                            vt_special_ok,
                            special_income_eligible,
                        ),
                    ),
                ),
            ),
        )

        # Rhode Island 210-RICR-50-00-1 § 1.9(A)(1), 210-RICR-50-00-6
        # § 6.4(C)(2)(a), & 42 U.S.C. § 1382h(b): confirmed § 1619(b)
        # beneficiaries and active cash SSI recipients (medicaid_ltss_ssi_income,
        # receives_ssi, or explicit ssi input unless re-evaluation applies) on
        # SPECIAL_INCOME are exempt from the new-applicant $2,982 gross cap.
        ri_ssi_income_exempt = np.zeros_like(special_income_eligible, dtype=bool)
        if np.any((state == states.RI) & (pathway == pathways.SPECIAL_INCOME)):
            ri_sim_inc = getattr(person, "simulation", None)
            ri_bn_inc = getattr(ri_sim_inc, "branch_name", "default")
            ri_ssi_h_inc = (
                person.get_holder("ssi")
                if ri_sim_inc is not None
                and "ssi" in ri_sim_inc.tax_benefit_system.variables
                else None
            )
            ri_ssi_in_ps_inc = (
                set(ri_ssi_h_inc.get_input_periods(branch_name=ri_bn_inc))
                & set(ri_ssi_h_inc.get_known_periods(branch_name=ri_bn_inc))
                if ri_ssi_h_inc is not None
                else set()
            )
            ri_ssi_cash_inc = np.zeros(person.count, dtype=bool)
            if period in ri_ssi_in_ps_inc:
                ri_ssi_cash_inc = ri_ssi_cash_inc | (person("ssi", period) > 0)
            if period.this_year in ri_ssi_in_ps_inc:
                ri_ssi_cash_inc = ri_ssi_cash_inc | (
                    person("ssi", period.this_year) > 0
                )
            ri_ssi_reeval_inc = person(
                "ri_medicaid_ltss_ssi_requires_reevaluation", period
            )
            ri_ssi_income_exempt = (
                (state == states.RI)
                & (pathway == pathways.SPECIAL_INCOME)
                & (
                    person("medicaid_ltss_has_section_1619b_ssi_status", period)
                    | (
                        ~ri_ssi_reeval_inc
                        & (
                            (person("medicaid_ltss_ssi_income", period) > 0)
                            | receives_ssi_for_period(
                                person, period, branch_name=ri_bn_inc
                            )
                            | ri_ssi_cash_inc
                        )
                    )
                )
            )

        # DC 29 DCMR § 9801.2 & Social Security Act § 1619(b): SSI recipients
        # (including SSA-confirmed § 1619(b) deemed SSI status) are
        # categorically exempt from the DC LTSS income test.
        dc_ssi_income_exempt = (state == states.DC) & (
            (person("medicaid_ltss_ssi_income", period) > 0)
            | receives_ssi_for_period(person, period, branch_name=branch_name)
            | person("medicaid_ltss_has_section_1619b_ssi_status", period)
        )

        eff_special_income_eligible = np.where(
            dc_special_income_couple_override_mask,
            dc_special_income_couple_ok,
            special_income_eligible,
        )
        return (
            (pathway == pathways.SPECIAL_INCOME)
            & (
                eff_special_income_eligible
                | ri_ssi_income_exempt
                | dc_ssi_income_exempt
            )
        ) | (
            (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
            & (
                dc_ssi_income_exempt
                | (
                    (state == states.WA)
                    & (
                        washington_institutional_mn_eligible
                        | washington_hcbs_mn_eligible
                    )
                )
                | va_institutional_mn_eligible
                | pa_institutional_mn_eligible
                | mi_institutional_mn_eligible
                | wi_institutional_mn_eligible
                | ri_institutional_mn_eligible
                | la_institutional_mn_eligible
                | wv_institutional_mn_eligible
                | md_institutional_mn_eligible
                | nc_institutional_mn_eligible
                | ks_institutional_mn_eligible
                | ne_institutional_mn_eligible
                | ut_institutional_mn_eligible
                | mt_institutional_mn_eligible
                | nd_institutional_mn_eligible
                | ma_institutional_mn_eligible
                | mn_institutional_mn_eligible
                | mo_institutional_mn_eligible
                | ct_institutional_mn_eligible
                | il_institutional_mn_eligible
                | me_institutional_mn_eligible
                | nh_institutional_mn_eligible
                | vt_institutional_mn_eligible
                | hi_institutional_mn_eligible
                | ca_institutional_mn_eligible
                | ny_institutional_mn_eligible
                | dc_institutional_mn_eligible
            )
        )


def compute_dc_same_room_couple_election(person, period, parameters):
    """Compute the coherent DC same-room couple combined-vs-separate election
    (CMS-approved SPA DC-22-0014 p. 10) directly from `person`'s current branch
    state — without any shared simulation-level cache or public income-formula
    invocation — so nested same-named branches never leak elections, 2-arg
    income reforms never raise TypeError, and pathway/income/resource gates
    agree identically."""
    from policyengine_us.tools.ltss_mn_inputs import (
        compute_medicaid_ltss_gross_earned_effective64,
        receives_ssi_for_period,
    )

    def _recover_cents(values):
        arr32 = np.asarray(values, dtype=np.float32)
        arr64 = arr32.astype(np.float64)
        rounded = np.round(arr64, 2)
        half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
        return np.where(
            (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
            rounded,
            arr64,
        )

    state = person.household("state_code", period)
    states = state.possible_values
    setting = person("medicaid_ltss_setting", period)
    settings = setting.possible_values
    dc_au_size = person("medicaid_ltss_non_delaware_assistance_unit_size", period)
    dc_is_couple = dc_au_size == 2
    dc_mu_couple = (
        (state == states.DC)
        & (setting == settings.INSTITUTIONAL)
        & dc_is_couple
        & (person.marital_unit.nb_persons() == 2)
        & (
            ~np.asarray(
                person("medicaid_ltss_has_community_spouse", period), dtype=bool
            )
        )
    )
    if not np.any(dc_mu_couple):
        z_b = np.zeros(person.count, dtype=bool)
        z_f = np.zeros(person.count, dtype=np.float64)
        return dc_mu_couple, z_b, z_f

    dc_sim = getattr(person, "simulation", None)
    branch_name = getattr(dc_sim, "branch_name", "default")
    p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
    dc_mos = int(float(p.dc.medically_needy.budget_months))
    dc_off_in = np.asarray(
        person("dc_medicaid_ltss_spenddown_budget_start_offset", period),
        dtype=np.int64,
    )
    dc_set_h = (
        person.get_holder("medicaid_ltss_setting") if dc_sim is not None else None
    )
    dc_set_in_ps = (
        set(dc_set_h.get_input_periods(branch_name=branch_name))
        if dc_set_h is not None
        else set()
    )
    dc_exp_h = (
        person.get_holder("medicaid_ltss_medically_needy_expenses")
        if dc_sim is not None
        else None
    )
    dc_exp_in_ps = (
        set(dc_exp_h.get_input_periods(branch_name=branch_name))
        if dc_exp_h is not None
        else set()
    )

    dc_total_cont = np.zeros(person.count, dtype=np.int64)
    dc_anchor_back = np.full(person.count, -1, dtype=np.int64)
    still_cont = np.ones(person.count, dtype=bool)
    dc_max_scan = 0
    if dc_set_in_ps:
        earliest_set = min(p_s.start for p_s in dc_set_in_ps)
        dc_max_scan = max(
            0,
            (period.start.year - earliest_set.year) * 12
            + (period.start.month - earliest_set.month),
        )
    for back in range(1, dc_max_scan + 1):
        if not np.any(still_cont):
            break
        pm = period.offset(-back, "month")
        if not any(pp.contains(pm) for pp in dc_set_in_ps):
            break
        pm_set = person("medicaid_ltss_setting", pm)
        pm_inst = pm_set == pm_set.possible_values.INSTITUTIONAL
        still_cont = still_cont & pm_inst
        dc_total_cont = np.where(still_cont, back, dc_total_cont)
        pm_off = np.asarray(
            person("dc_medicaid_ltss_spenddown_budget_start_offset", pm),
            dtype=np.int64,
        )
        has_anchor = (
            still_cont & (dc_anchor_back < 0) & (pm_off >= 0) & (pm_off < dc_mos)
        )
        dc_anchor_back = np.where(has_anchor, back + pm_off, dc_anchor_back)
    dc_auto_off = np.where(
        dc_anchor_back >= 0, dc_anchor_back % dc_mos, dc_total_cont % dc_mos
    )
    dc_start_off = np.where(
        (dc_off_in >= 0) & (dc_off_in < dc_mos), dc_off_in, dc_auto_off
    )

    def _dc_month_parts(mp):
        ssi_ex = parameters(mp).gov.ssa.ssi.income.exclusions
        ge_eff64, ge_is_ref = compute_medicaid_ltss_gross_earned_effective64(
            person, mp, parameters, branch_name=branch_name
        )
        qit_e = person("medicaid_ltss_qit_adjusted_earned_income", mp)
        qit_u = person("medicaid_ltss_qit_adjusted_unearned_income", mp)
        mn_e = (
            np.maximum(ge_eff64, 0.0) if ge_is_ref else _recover_cents(max_(qit_e, 0))
        )
        mn_u_gross = _recover_cents(max_(qit_u, 0))
        mn_va_aa = _recover_cents(
            max_(person("medicaid_ltss_va_aid_and_attendance_income", mp), 0)
        )
        mn_non_inc = _recover_cents(
            max_(person("medicaid_ltss_excluded_non_income", mp), 0)
        )
        raw_id = _recover_cents(
            max_(person("medicaid_ltss_interest_income", mp), 0)
        ) + _recover_cents(max_(person("medicaid_ltss_dividend_income", mp), 0))
        cnt_id = _recover_cents(
            max_(person("medicaid_ltss_countable_interest_and_dividend_income", mp), 0)
        )
        int_div_ex = np.maximum(raw_id - cnt_id, 0.0)
        mn_ssi = _recover_cents(max_(person("medicaid_ltss_ssi_income", mp), 0))
        mn_nb_bar = _recover_cents(
            max_(person("medicaid_ltss_qit_adjusted_needs_based_income", mp), 0)
        )
        mn_u_net = np.maximum(
            mn_u_gross - mn_va_aa - mn_non_inc - int_div_ex - mn_ssi, 0.0
        )
        mn_irwe = _recover_cents(
            max_(
                person("medicaid_ltss_excluded_impairment_related_work_expenses", mp),
                0,
            )
        )
        mn_bwe = _recover_cents(
            max_(person("medicaid_ltss_blind_work_expenses", mp), 0)
        )
        gen_u = np.minimum(np.maximum(mn_u_net - mn_nb_bar, 0.0), float(ssi_ex.general))
        rem_gen = np.maximum(float(ssi_ex.general) - gen_u, 0.0)
        ind_ce = np.maximum(
            np.maximum(mn_e - rem_gen - float(ssi_ex.earned) - mn_irwe, 0.0)
            * (1.0 - float(ssi_ex.earned_share))
            - mn_bwe,
            0.0,
        )
        ind_abd_ci = np.maximum(mn_u_net - gen_u, 0.0) + ind_ce
        ov_v = _recover_cents(person("medicaid_ltss_countable_income_override", mp))
        ci_mk = np.asarray(
            person("medicaid_ltss_countable_income_explicit_marker", mp), dtype=bool
        )
        has_ov = (ov_v >= 0.0) | ci_mk
        ci_direct = _recover_cents(
            max_(person("medicaid_ltss_countable_income", mp), 0)
        )
        ind_ci = np.where(ov_v >= 0.0, ov_v, np.where(ci_mk, ci_direct, ind_abd_ci))
        comb_un = np.asarray(person.marital_unit.sum(mn_u_net), dtype=np.float64)
        comb_nb = np.asarray(person.marital_unit.sum(mn_nb_bar), dtype=np.float64)
        comb_ea = np.asarray(person.marital_unit.sum(mn_e), dtype=np.float64)
        comb_irwe = np.asarray(person.marital_unit.sum(mn_irwe), dtype=np.float64)
        comb_bwe = np.asarray(person.marital_unit.sum(mn_bwe), dtype=np.float64)
        c_gen_u = np.minimum(np.maximum(comb_un - comb_nb, 0.0), float(ssi_ex.general))
        c_rem_gen = np.maximum(float(ssi_ex.general) - c_gen_u, 0.0)
        c_ce = np.maximum(
            np.maximum(comb_ea - c_rem_gen - float(ssi_ex.earned) - comb_irwe, 0.0)
            * (1.0 - float(ssi_ex.earned_share))
            - comb_bwe,
            0.0,
        )
        any_ov = np.asarray(person.marital_unit.any(has_ov), dtype=bool)
        comb_ci = np.where(
            any_ov,
            np.asarray(person.marital_unit.sum(ind_ci), dtype=np.float64),
            np.maximum(comb_un - c_gen_u, 0.0) + c_ce,
        )
        coc = _recover_cents(max_(person("medicaid_ltss_cost_of_care", mp), 0))
        hosp = np.asarray(person("medicaid_ltss_is_hospital_inpatient", mp), dtype=bool)
        coc_eff = np.where(hosp, 0.0, coc)
        exp_eff = _recover_cents(
            max_(person("medicaid_ltss_medically_needy_expenses", mp), 0)
        )
        return ind_ci, comb_ci, coc_eff, exp_eff

    cur_ind_ci, cur_comb_ci, cur_coc, cur_exp = _dc_month_parts(period)
    cur_comb_coc = np.asarray(person.marital_unit.sum(cur_coc), dtype=np.float64)
    cur_comb_exp = np.asarray(person.marital_unit.sum(cur_exp), dtype=np.float64)
    prior_ex = np.zeros(person.count, dtype=np.float64)
    prior_coc = np.zeros(person.count, dtype=np.float64)
    prior_bills = np.zeros(person.count, dtype=np.float64)
    prior_ind_ex = np.zeros(person.count, dtype=np.float64)
    prior_ind_coc = np.zeros(person.count, dtype=np.float64)
    prior_ind_bills = np.zeros(person.count, dtype=np.float64)
    max_back = int(np.max(dc_start_off)) if person.count else 0
    for back in range(1, max_back + 1):
        in_win = dc_start_off >= back
        if not np.any(in_win):
            continue
        pm = period.offset(-back, "month")
        pm_ind_ci, pm_comb_ci, pm_coc, pm_exp = _dc_month_parts(pm)
        pm_exp_eff = (
            pm_exp if pm in dc_exp_in_ps else np.zeros(person.count, dtype=np.float64)
        )
        pm_p_dc = parameters(
            pm
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.dc
        pm_mnil_ind = float(pm_p_dc.medically_needy.income_level.individual)
        pm_mnil_cpl = float(pm_p_dc.medically_needy.income_level.couple)
        prior_ex = np.where(
            in_win, prior_ex + np.maximum(pm_comb_ci - pm_mnil_cpl, 0.0), prior_ex
        )
        prior_coc = np.where(
            in_win,
            prior_coc + np.asarray(person.marital_unit.sum(pm_coc), dtype=np.float64),
            prior_coc,
        )
        prior_bills = np.where(
            in_win,
            prior_bills
            + np.asarray(person.marital_unit.sum(pm_exp_eff), dtype=np.float64),
            prior_bills,
        )
        prior_ind_ex = np.where(
            in_win,
            prior_ind_ex + np.maximum(pm_ind_ci - pm_mnil_ind, 0.0),
            prior_ind_ex,
        )
        prior_ind_coc = np.where(in_win, prior_ind_coc + pm_coc, prior_ind_coc)
        prior_ind_bills = np.where(
            in_win, prior_ind_bills + pm_exp_eff, prior_ind_bills
        )
    rem_mos = (dc_mos - dc_start_off).astype(np.float64)
    rem_ex = np.zeros(person.count, dtype=np.float64)
    rem_ind_ex = np.zeros(person.count, dtype=np.float64)
    for fwd in range(dc_mos):
        in_rem = (dc_mos - dc_start_off) > fwd
        if not np.any(in_rem):
            continue
        pf = period.offset(fwd, "month") if fwd > 0 else period
        pf_p_dc = parameters(
            pf
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.dc
        pf_mnil_ind = float(pf_p_dc.medically_needy.income_level.individual)
        pf_mnil_cpl = float(pf_p_dc.medically_needy.income_level.couple)
        rem_ex = np.where(
            in_rem, rem_ex + np.maximum(cur_comb_ci - pf_mnil_cpl, 0.0), rem_ex
        )
        rem_ind_ex = np.where(
            in_rem,
            rem_ind_ex + np.maximum(cur_ind_ci - pf_mnil_ind, 0.0),
            rem_ind_ex,
        )
    cur_exp_once = np.where(period in dc_exp_in_ps, cur_comb_exp, 0.0)
    cur_ind_exp_once = np.where(period in dc_exp_in_ps, cur_exp, 0.0)
    dc_combined_ok = np.round(prior_ex + rem_ex, 6) <= np.round(
        prior_coc + rem_mos * cur_comb_coc + prior_bills + cur_exp_once, 6
    )
    dc_separate_ok = np.round(prior_ind_ex + rem_ind_ex, 6) <= np.round(
        prior_ind_coc + rem_mos * cur_coc + prior_ind_bills + cur_ind_exp_once, 6
    )

    dc_ind_r_f32 = np.asarray(
        max_(person("medicaid_ltss_individual_countable_resources", period), 0),
        dtype=np.float32,
    )
    dc_ind_r_res = np.asarray(
        person(
            "medicaid_ltss_individual_countable_resources_precision_residual", period
        ),
        dtype=np.float32,
    )
    dc_ind_r64 = np.where(
        dc_ind_r_res != 0.0,
        dc_ind_r_f32.astype(np.float64) + dc_ind_r_res.astype(np.float64),
        _recover_cents(dc_ind_r_f32),
    )
    dc_cr_cents = person("medicaid_ltss_countable_resources_cents", period)
    dc_cr_f32 = np.asarray(
        max_(person("medicaid_ltss_countable_resources", period), 0), dtype=np.float32
    )
    dc_cr_res = np.asarray(
        person("medicaid_ltss_countable_resources_precision_residual", period),
        dtype=np.float32,
    )
    dc_agg_r64 = np.where(
        dc_cr_cents >= 0,
        dc_cr_cents.astype(np.float64) / 100.0,
        np.where(
            dc_cr_res != 0.0,
            dc_cr_f32.astype(np.float64) + dc_cr_res.astype(np.float64),
            _recover_cents(dc_cr_f32),
        ),
    )
    dc_cr_row_exp = _row_explicit_input_in_sim(
        person, period, "medicaid_ltss_countable_resources", branch_name=branch_name
    )
    dc_ind_row_exp = _row_explicit_input_in_sim(
        person,
        period,
        "medicaid_ltss_individual_countable_resources",
        branch_name=branch_name,
    )
    dc_mu_has_ind_r = np.asarray(
        person.marital_unit.any(dc_ind_row_exp | (dc_ind_r64 > 0.0)), dtype=bool
    )
    dc_mu_has_agg_r = np.asarray(
        person.marital_unit.any(dc_cr_row_exp | (dc_cr_cents >= 0)), dtype=bool
    )
    dc_mu_max_agg_r64 = np.asarray(
        person.marital_unit.max(
            np.where(dc_cr_row_exp | (dc_cr_cents >= 0), dc_agg_r64, 0.0)
        ),
        dtype=np.float64,
    )
    dc_ind_res_eff64 = np.where(
        dc_mu_has_ind_r,
        dc_ind_r64,
        np.where(dc_mu_has_agg_r, dc_mu_max_agg_r64, dc_ind_r64),
    )
    dc_cpl_res_eff64 = np.where(
        dc_mu_has_ind_r,
        np.asarray(person.marital_unit.sum(dc_ind_r64), dtype=np.float64),
        np.where(
            dc_mu_has_agg_r,
            dc_mu_max_agg_r64,
            np.asarray(person.marital_unit.sum(dc_ind_r64), dtype=np.float64),
        ),
    )
    dc_ssi_ex = (
        (person("medicaid_ltss_ssi_income", period) > 0)
        | receives_ssi_for_period(person, period, branch_name=branch_name)
        | np.asarray(
            person("medicaid_ltss_has_section_1619b_ssi_status", period), dtype=bool
        )
    )
    dc_comb_res_ok = dc_ssi_ex | (
        np.round(dc_cpl_res_eff64, 6) <= np.round(float(p.dc.resources.couple), 6)
    )
    dc_sep_res_ok = dc_ssi_ex | (
        np.round(dc_ind_res_eff64, 6) <= np.round(float(p.dc.resources.individual), 6)
    )
    dc_si_lim64 = _recover_cents(person("medicaid_ltss_special_income_limit", period))
    dc_ind_ci_si64 = _recover_cents(
        person("medicaid_ltss_individual_countable_income", period)
    )
    dc_comb_ci_si64 = np.asarray(
        person.marital_unit.sum(dc_ind_ci_si64), dtype=np.float64
    )
    dc_si_comb_ok = dc_ssi_ex | (
        np.round(dc_comb_ci_si64, 6) <= np.round(dc_si_lim64, 6)
    )
    dc_si_sep_ok = dc_ssi_ex | (np.round(dc_ind_ci_si64, 6) <= np.round(dc_si_lim64, 6))
    dc_eff_comb_inc_ok = dc_si_comb_ok | dc_combined_ok | dc_ssi_ex
    dc_eff_sep_inc_ok = dc_si_sep_ok | dc_separate_ok | dc_ssi_ex
    dc_comb_cnt = np.asarray(
        person.marital_unit.sum(dc_eff_comb_inc_ok & dc_comb_res_ok), dtype=np.int64
    )
    dc_sep_cnt = np.asarray(
        person.marital_unit.sum(dc_eff_sep_inc_ok & dc_sep_res_ok), dtype=np.int64
    )
    dc_elect_comb = (dc_comb_cnt > dc_sep_cnt) | (
        (dc_comb_cnt == dc_sep_cnt) & (dc_comb_cnt > 0)
    )
    return dc_mu_couple, dc_elect_comb, dc_comb_ci_si64
