from policyengine_core.variables import QuantityType
from policyengine_us.model_api import *
from policyengine_us.tools.ltss_mn_inputs import ltss_is_hospital_inpatient_at


def _b8_row_explicit_at(person, tp, var_name, branch_name="default"):
    """Exact per-row mask of whether each person row directly supplied
    ``var_name`` at ``tp`` (not padded or carried-forward from another row)."""
    sim = getattr(person, "simulation", None)
    if sim is None:
        return np.zeros(person.count, dtype=bool)
    mk_name = f"{var_name}_explicit_marker"
    if mk_name in sim.tax_benefit_system.variables:
        mk_h = person.get_holder(mk_name)
        if mk_h is not None and tp in mk_h.get_input_periods(branch_name=branch_name):
            mk_a = mk_h.get_array(tp, branch_name=branch_name)
            if mk_a is not None:
                return np.asarray(mk_a, dtype=bool)
    h = person.get_holder(var_name)
    if h is None or tp not in h.get_input_periods(branch_name=branch_name):
        return np.zeros(person.count, dtype=bool)
    rec = getattr(h, "_ltss_set_inputs", None)
    if rec and any(
        isinstance(bp, tuple) and len(bp) >= 2 and bp[1] == tp for bp in rec
    ):
        return np.ones(person.count, dtype=bool)
    sit = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    if sit is None:
        anc = getattr(sim, "parent_branch", None)
        while anc is not None and sit is None:
            sit = getattr(anc, "situation_input", None) or getattr(
                anc, "_ltss_builder_input", None
            )
            anc = getattr(anc, "parent_branch", None)
    if isinstance(sit, dict) and isinstance(sit.get("people"), dict):
        pids = list(sit["people"].keys())
        if pids and (person.count % len(pids)) == 0:
            from policyengine_core import periods as _pe_b8_exp

            ps = str(tp)
            ys = str(tp.start.year)
            flags = []
            for pid in pids:
                pd = sit["people"].get(pid)
                vm = pd.get(var_name) if isinstance(pd, dict) else None
                hit = False
                if isinstance(vm, dict):
                    for _k_vm, _v_vm in vm.items():
                        if _v_vm is None:
                            continue
                        try:
                            _k_s = str(_pe_b8_exp.period(str(_k_vm)))
                        except Exception:
                            _k_s = str(_k_vm)
                        if _k_s == ps or (tp.unit == "year" and _k_s == ys):
                            hit = True
                            break
                flags.append(hit)
            bm = np.asarray(flags, dtype=bool)
            rep = person.count // len(pids)
            return np.tile(bm, rep) if rep > 1 else bm
    return np.ones(person.count, dtype=bool)


def _b8_run_formula_gated(sim, v_obj, person, tp, dtype=np.float64):
    """Run ``v_obj``'s active formula/adds/subtracts at ``tp`` while honoring
    abolitions, neutralization, ``v_obj.end``, and ``v_obj.defined_for``
    (matching Core's ``calculate``)."""
    end_d = getattr(v_obj, "end", None)
    def_v = getattr(v_obj, "default_value", 0)
    if getattr(v_obj, "is_neutralized", False):
        return np.full(person.count, def_v, dtype=dtype)
    try:
        _ab_node = getattr(sim.tax_benefit_system.parameters.gov, "abolitions", None)
        _vn_ab = getattr(v_obj, "name", None)
        if (
            _ab_node is not None
            and _vn_ab is not None
            and _vn_ab in getattr(_ab_node, "children", {})
            and bool(sim.tax_benefit_system.parameters(tp).gov.abolitions[_vn_ab])
        ):
            return np.full(person.count, def_v, dtype=dtype)
    except Exception:
        pass
    if end_d is not None and str(tp.start) > str(end_d):
        return np.full(person.count, def_v, dtype=dtype)
    df_name = getattr(v_obj, "defined_for", None)
    df_mask = None
    if df_name is not None:
        df_mask = np.asarray(
            sim.calculate(df_name, tp, map_to=v_obj.entity.key) > 0, dtype=bool
        )
        if not np.any(df_mask):
            return np.full(person.count, def_v, dtype=dtype)
    try:
        f_val = sim._run_formula(v_obj, person, tp)
    except Exception:
        return None
    if f_val is None:
        return None
    f_arr = np.broadcast_to(np.asarray(f_val, dtype=dtype), (person.count,))
    if df_mask is not None:
        f_arr = np.where(df_mask, f_arr, np.full(person.count, def_v, dtype=dtype))
    return f_arr


def _b8_eval_reformed_for_non_direct(
    person, tp, var_name, raw_val, res_val, branch_name="default"
):
    """When ``var_name`` has a dated formula/adds/subtracts reform at ``tp``
    AND another household supplied a direct input at ``tp``, preserve direct
    rows' inputs while evaluating the dated formula (with ``defined_for`` and
    ``end`` gating) for non-direct rows."""
    sim = getattr(person, "simulation", None)
    if sim is None:
        return raw_val, res_val
    from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

    tbs = sim.tax_benefit_system
    if not _is_var_reformed(tbs, var_name, period_obj=tp):
        return raw_val, res_val
    h = person.get_holder(var_name)
    if h is None or tp not in h.get_input_periods(branch_name=branch_name):
        return raw_val, res_val
    direct_m = _b8_row_explicit_at(person, tp, var_name, branch_name=branch_name)
    if np.all(direct_m):
        return raw_val, res_val
    v_obj = tbs.variables.get(var_name)
    if v_obj is None:
        return raw_val, res_val
    f_arr = _b8_run_formula_gated(sim, v_obj, person, tp, dtype=np.float64)
    if f_arr is None:
        return raw_val, res_val
    raw_arr = np.asarray(raw_val, dtype=np.float64)
    res_arr = np.asarray(res_val, dtype=np.float64)
    blended_val = np.where(direct_m, raw_arr, f_arr)
    blended_res = np.where(direct_m, res_arr, 0.0)
    return blended_val, blended_res


def _mo_pre2026_month_qual_and_surplus(person, p_m, parameters, branch_name="default"):
    """Evaluate a pre-2026 Missouri institutional child (< 19) historical month
    for Continuous Eligibility for Children (CEC) carryover into 2026+
    (Approved SPA MO-24-0001 p. 8; 42 C.F.R. § 435.926; RSMo § 208.010.2(7)).

    Because LTSS formulas start on 2026-01-01, a child already enrolled in
    Missouri institutional MO HealthNet in late 2025 (e.g., Dec 2025 during MO
    FY 2026, Jul 2025-Jun 2026) would otherwise read UNMODELED / False when
    scanned from Jan 2026. This helper checks Missouri's FY 2026 institutional
    child eligibility ($6,129.70 individual resource limit, $50 PNA, vendor
    surplus <= non-acute cost of care, disability-based MO ABD under age 18)
    and returns `(qual_mask, surplus64, is_midmonth)`.
    """
    from policyengine_us.tools.ltss_mn_inputs import compute_ltss_month_age
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_financial_pathway import (
        ssdi_active_in_period,
    )

    state_m = person.household("state_code", p_m)
    states_m = state_m.possible_values
    setting_m = person("medicaid_ltss_setting", p_m)
    settings_m = setting_m.possible_values
    waiver_m = person("medicaid_ltss_waiver", p_m)
    waivers_m = waiver_m.possible_values
    age_m, _ = compute_ltss_month_age(person, p_m, branch_name=branch_name)
    in_mo_child = (
        (state_m == states_m.MO)
        & (setting_m == settings_m.INSTITUTIONAL)
        & (waiver_m == waivers_m.NONE)
        & (age_m < 19)
    )
    if not np.any(in_mo_child):
        z_b = np.zeros(person.count, dtype=bool)
        return z_b, np.full(person.count, np.inf, dtype=np.float64), z_b

    p_ltc_m = parameters(p_m).gov.hhs.medicaid.eligibility.long_term_care
    p_ref = p_ltc_m.financial
    is_dis_m = (
        np.asarray(person("is_ssi_disabled", p_m.this_year), dtype=bool)
        | ssdi_active_in_period(person, p_m)
        | (
            np.asarray(
                person("meets_ssi_disability_criteria", p_m.this_year), dtype=bool
            )
            & (~np.asarray(person("ssi_engaged_in_sga", p_m.this_year), dtype=bool))
        )
    )
    is_blind_m = np.asarray(person("is_blind", p_m.this_year), dtype=bool)
    mo_blind_disq_m = np.asarray(
        person("mo_medicaid_ltss_blind_route_disqualified", p_m), dtype=bool
    )
    abd_exp_m = np.asarray(
        person("is_ssi_aged_blind_disabled", p_m.this_year), dtype=bool
    )
    cat_ok_m = (
        is_dis_m
        | ((age_m >= 18) & is_blind_m & (~mo_blind_disq_m))
        | (abd_exp_m & (age_m >= 18) & (~mo_blind_disq_m))
    )

    # Resources: period-dated RSMo § 208.010.2(7) statutory CPI-U individual
    # limit (e.g., $5,957.25 in FY 2025 / June 2025; $6,129.70 in FY 2026 /
    # Jul 2025-Jun 2026, inclusive <=); cent-recover float32 inputs so exact
    # boundaries pass without ULP noise (Batch 13 R14 P1 #7).
    def _mo_hist_rec_cents(v_in):
        a32 = np.asarray(v_in, dtype=np.float32)
        a64 = a32.astype(np.float64)
        r2 = np.round(a64, 2)
        hulp = 0.5 * np.spacing(np.abs(a32)).astype(np.float64)
        return np.where((hulp < 0.005) & (np.abs(a64 - r2) <= hulp * 1.01), r2, a64)

    res_lim_m = float(p_ref.mo.resources.individual)
    raw_cr = _mo_hist_rec_cents(person("medicaid_ltss_countable_resources", p_m))
    raw_ir = _mo_hist_rec_cents(
        person("medicaid_ltss_individual_countable_resources", p_m)
    )
    res_val = np.where(raw_cr > 0.0, raw_cr, np.maximum(raw_ir, 0.0))
    res_ok_m = np.round(res_val, 6) <= np.round(res_lim_m, 6)
    # MO DSS § 0815.065.00: short institutional stays <= 30 days remain
    # subject to parental deeming and fail closed rather than starting CEC.
    mo_short_deem_m = (
        (age_m < 18)
        & (person.marital_unit.nb_persons() == 1)
        & np.asarray(
            person("mo_medicaid_ltss_minor_treated_as_living_with_parents", p_m),
            dtype=bool,
        )
    )
    # Home equity: period-dated federal minimum limit plus statutory exemptions
    # (acute hospital, hardship waiver, resident spouse/child, pre-2006
    # grandfathering — 42 U.S.C. § 1396p(f); Batch 13 R16 P1 #11).
    hosp_m = np.asarray(person("medicaid_ltss_is_hospital_inpatient", p_m), dtype=bool)
    he_exc_m = (
        hosp_m
        | np.asarray(
            person("medicaid_ltss_home_equity_hardship_waiver", p_m), dtype=bool
        )
        | np.asarray(person("medicaid_ltss_home_occupied_by_spouse", p_m), dtype=bool)
        | np.asarray(
            person("medicaid_ltss_home_occupied_by_child_under_21", p_m), dtype=bool
        )
        | np.asarray(
            person("medicaid_ltss_home_occupied_by_blind_or_disabled_child", p_m),
            dtype=bool,
        )
        | np.asarray(
            person("medicaid_ltss_grandfathered_pre_2006_home_equity", p_m),
            dtype=bool,
        )
    )
    hmv_c = np.asarray(
        person("medicaid_ltss_home_market_value_cents", p_m), dtype=np.int64
    )
    hmv = np.where(
        hmv_c >= 0,
        hmv_c.astype(np.float64) / 100.0,
        np.maximum(
            np.asarray(
                person("medicaid_ltss_home_market_value", p_m), dtype=np.float64
            ),
            0.0,
        ),
    )
    henc_c = np.asarray(
        person("medicaid_ltss_home_encumbrances_cents", p_m), dtype=np.int64
    )
    henc = np.where(
        henc_c >= 0,
        henc_c.astype(np.float64) / 100.0,
        np.maximum(
            np.asarray(
                person("medicaid_ltss_home_encumbrances", p_m), dtype=np.float64
            ),
            0.0,
        ),
    )
    hshr_raw = np.asarray(
        person("medicaid_ltss_home_ownership_share", p_m), dtype=np.float64
    )
    hshr_num = np.asarray(
        person("medicaid_ltss_home_ownership_share_numerator", p_m), dtype=np.int64
    )
    hshr_den = np.asarray(
        person("medicaid_ltss_home_ownership_share_denominator", p_m), dtype=np.int64
    )
    has_rat_sh = (hshr_num >= 0) | (hshr_den != 0)
    valid_rat_sh = (hshr_num >= 0) & (hshr_den > 0) & (hshr_num <= hshr_den)
    valid_flt_sh = (hshr_raw >= 0.0) & (hshr_raw <= 1.0)
    valid_sh = np.where(has_rat_sh, valid_rat_sh, valid_flt_sh)
    hshr = np.where(
        has_rat_sh,
        np.where(
            valid_rat_sh, hshr_num.astype(np.float64) / np.maximum(hshr_den, 1), 1.0
        ),
        np.clip(hshr_raw, 0.0, 1.0),
    )
    he_lim_m = float(p_ltc_m.home_equity.minimum_limit)
    # Batch 13 R18/R19 P1 #6: Mirror medicaid_ltss_home_equity_eligible's exact
    # Fraction + float32 decimal-share + NaN/Inf semantics so $912,500 * 0.8 =
    # $730,000 passes, $1,042,857.15 * 0.7 = $730,000.005 fails, exact rational
    # fractions work with zero slack, and infinite market values never raise.
    from fractions import Fraction as _MoFrac

    def _mo_cur_frac(raw_val32):
        val32 = np.float32(raw_val32)
        val64 = float(val32)
        rounded2 = round(val64, 2)
        if (
            float(0.5 * np.spacing(abs(val32))) < 0.005
            and np.float32(rounded2) == val32
            and np.float32(round(rounded2 - 0.01, 2)) != val32
            and np.float32(round(rounded2 + 0.01, 2)) != val32
        ):
            return _MoFrac(f"{rounded2:.2f}")
        return _MoFrac(val64)

    _he_exact_ok = np.zeros(person.count, dtype=bool)
    for _ih in range(person.count):
        if he_exc_m[_ih]:
            _he_exact_ok[_ih] = True
            continue
        if not valid_sh[_ih]:
            continue
        _sh_f = (
            _MoFrac(int(hshr_num[_ih]), int(hshr_den[_ih]))
            if has_rat_sh[_ih]
            else _MoFrac(str(np.float32(hshr_raw[_ih])))
        )
        _hv_v = float(hmv_c[_ih]) / 100.0 if hmv_c[_ih] >= 0 else float(hmv[_ih])
        _en_v = float(henc_c[_ih]) / 100.0 if henc_c[_ih] >= 0 else float(henc[_ih])
        if np.isnan(he_lim_m) or np.isnan(_hv_v) or np.isnan(_en_v):
            continue
        if np.isinf(_hv_v) or np.isinf(_en_v):
            _net_inf = _hv_v - _en_v
            if np.isnan(_net_inf):
                continue
            elif _net_inf <= 0.0:
                _he_exact_ok[_ih] = he_lim_m >= 0.0
            else:
                _he_exact_ok[_ih] = (_sh_f == 0 and he_lim_m >= 0.0) or (
                    np.isinf(he_lim_m) and he_lim_m > 0
                )
            continue
        if np.isinf(he_lim_m):
            _he_exact_ok[_ih] = he_lim_m > 0
            continue
        _mv_f = (
            _MoFrac(int(hmv_c[_ih]), 100) if hmv_c[_ih] >= 0 else _mo_cur_frac(hmv[_ih])
        )
        _en_f = (
            _MoFrac(int(henc_c[_ih]), 100)
            if henc_c[_ih] >= 0
            else _mo_cur_frac(henc[_ih])
        )
        _net_f = _mv_f - _en_f
        if _net_f <= 0:
            _he_exact_ok[_ih] = True
            continue
        _he_lim_f = _MoFrac(str(he_lim_m))
        _he_exact_ok[_ih] = (_net_f * _sh_f) <= _he_lim_f
    he_ok_m = _he_exact_ok
    # Assistance-unit size & non-acute institutional setting (acute hospital
    # stays and au_size == 0 fail closed in MO and cannot anchor CEC).
    au_size_m = np.asarray(
        person("medicaid_ltss_non_delaware_assistance_unit_size", p_m), dtype=np.int32
    )
    has_cs_m = np.asarray(person("medicaid_ltss_has_community_spouse", p_m), dtype=bool)
    mo_both_inst_m = (
        (person.marital_unit.nb_persons() == 2)
        & (
            person.marital_unit.sum(
                person("medicaid_ltss_setting", p_m)
                == person("medicaid_ltss_setting", p_m).possible_values.INSTITUTIONAL
            )
            == 2
        )
        & np.asarray(
            person.marital_unit("mo_medicaid_ltss_spouses_share_same_room", p_m),
            dtype=bool,
        )
    )
    au_ok_m = (au_size_m == 1) | ((au_size_m == 2) & (~has_cs_m) & mo_both_inst_m)
    # Income & vendor surplus using MO DSS § 0805.015.10 & § 0815.030.05 rules
    # ($50 PNA; exclude verified VA Aid & Attendance and federal non-income
    # exclusions; honor explicit medicaid_ltss_individual_countable_income /
    # medicaid_ltss_countable_income overrides — Batch 13 R16 P1 #12).
    ci_ov_m = np.asarray(
        person("medicaid_ltss_countable_income_override", p_m), dtype=np.float64
    )
    ind_ov_m = np.asarray(
        person("medicaid_ltss_individual_countable_income_override", p_m),
        dtype=np.float64,
    )
    ci_ov_m = np.where((ci_ov_m < 0.0) & (ind_ov_m >= 0.0), ind_ov_m, ci_ov_m)
    ind_ci_h_m = (
        person.get_holder("medicaid_ltss_individual_countable_income")
        if getattr(person, "simulation", None) is not None
        else None
    )
    if ind_ci_h_m is not None and p_m in set(
        ind_ci_h_m.get_input_periods(branch_name=branch_name)
    ):
        ind_ci_m = np.asarray(
            person("medicaid_ltss_individual_countable_income", p_m), dtype=np.float64
        )
        ind_mk_m = np.asarray(
            person("medicaid_ltss_individual_countable_income_explicit_marker", p_m),
            dtype=bool,
        )
        ci_ov_m = np.where(
            (ci_ov_m < 0.0) & (ind_mk_m | (ind_ci_m > 0.0)), ind_ci_m, ci_ov_m
        )
    tot_ci_h_m = (
        person.get_holder("medicaid_ltss_countable_income")
        if getattr(person, "simulation", None) is not None
        else None
    )
    if tot_ci_h_m is not None and p_m in set(
        tot_ci_h_m.get_input_periods(branch_name=branch_name)
    ):
        tot_ci_m = np.asarray(
            person("medicaid_ltss_countable_income", p_m), dtype=np.float64
        )
        tot_mk_m = np.asarray(
            person("medicaid_ltss_countable_income_explicit_marker", p_m),
            dtype=bool,
        )
        ci_ov_m = np.where(
            (ci_ov_m < 0.0) & (tot_mk_m | (tot_ci_m > 0.0)), tot_ci_m, ci_ov_m
        )
    rep_u_m = np.asarray(
        person("medicaid_ltss_reported_gross_unearned_income", p_m), dtype=np.float64
    )
    rep_e_m = np.asarray(
        person("medicaid_ltss_reported_gross_earned_income", p_m), dtype=np.float64
    )
    ov_u_m = np.asarray(
        person("medicaid_ltss_gross_unearned_income_override", p_m), dtype=np.float64
    )
    ov_e_m = np.asarray(
        person("medicaid_ltss_gross_earned_income_override", p_m), dtype=np.float64
    )
    from policyengine_us.tools.ltss_mn_inputs import resolve_ssdi_monthly_amount64

    ann_u_m = np.maximum(
        np.asarray(person("ssi_unearned_income", p_m.this_year), dtype=np.float64),
        0.0,
    ) / float(MONTHS_IN_YEAR)
    # Honor monthly SSDI overrides in pre-2026 historical MO months (e.g.,
    # December 2025 $6,100 monthly SSDI) instead of reading only annual
    # ssi_unearned_income / 12 (Batch 13 R15 P1 #6).
    ann_ssdi_m = np.maximum(
        np.asarray(
            person("social_security_disability", p_m.this_year), dtype=np.float64
        ),
        0.0,
    ) / float(MONTHS_IN_YEAR)
    eff_ssdi_m = resolve_ssdi_monthly_amount64(person, p_m, branch_name=branch_name)
    ann_u_m = np.maximum(ann_u_m - ann_ssdi_m + eff_ssdi_m, 0.0)
    ann_e_m = np.maximum(
        np.asarray(person("ssi_earned_income", p_m.this_year), dtype=np.float64),
        0.0,
    ) / float(MONTHS_IN_YEAR)
    u_m = np.where(
        ov_u_m >= 0.0,
        _mo_hist_rec_cents(np.maximum(ov_u_m, 0.0)),
        np.where(
            rep_u_m >= 0.0,
            _mo_hist_rec_cents(np.maximum(rep_u_m, 0.0)),
            ann_u_m,
        ),
    )
    e_m = np.where(
        ov_e_m >= 0.0,
        _mo_hist_rec_cents(np.maximum(ov_e_m, 0.0)),
        np.where(
            rep_e_m >= 0.0,
            _mo_hist_rec_cents(np.maximum(rep_e_m, 0.0)),
            ann_e_m,
        ),
    )
    excl_ni_m = _mo_hist_rec_cents(
        np.maximum(
            np.asarray(
                person("medicaid_ltss_excluded_non_income", p_m), dtype=np.float64
            ),
            0.0,
        )
    )
    va_aa_m = _mo_hist_rec_cents(
        np.maximum(
            np.asarray(
                person("medicaid_ltss_va_aid_and_attendance_income", p_m),
                dtype=np.float64,
            ),
            0.0,
        )
    )
    gross_m = np.where(
        ci_ov_m >= 0.0,
        _mo_hist_rec_cents(np.maximum(ci_ov_m, 0.0)),
        np.maximum(u_m + e_m - excl_ni_m - va_aa_m, 0.0),
    )
    ssi_m = np.where(
        ci_ov_m >= 0.0,
        0.0,
        np.minimum(
            np.maximum(
                np.asarray(person("medicaid_ltss_ssi_income", p_m), dtype=np.float64),
                0.0,
            ),
            gross_m,
        ),
    )
    cert_sw_m = np.asarray(
        person("mo_medicaid_ltss_is_certified_sheltered_workshop_eligible", p_m),
        dtype=bool,
    )
    shelt_m = np.where(
        ci_ov_m >= 0.0,
        0.0,
        np.where(
            cert_sw_m,
            e_m,
            np.minimum(
                np.maximum(
                    np.asarray(
                        person("mo_medicaid_ltss_sheltered_workshop_earnings", p_m),
                        dtype=np.float64,
                    ),
                    0.0,
                )
                + np.maximum(
                    np.asarray(
                        person(
                            "mo_medicaid_ltss_patient_worker_subminimum_earnings", p_m
                        ),
                        dtype=np.float64,
                    ),
                    0.0,
                ),
                e_m,
            ),
        ),
    )
    pna_m = float(p_ref.mo.medically_needy.personal_needs_allowance) + np.maximum(
        np.asarray(
            person("mo_medicaid_ltss_child_support_pna_increase", p_m),
            dtype=np.float64,
        ),
        0.0,
    )
    fam_m = np.maximum(
        np.asarray(person("mo_medicaid_ltss_family_allowance", p_m), dtype=np.float64),
        0.0,
    )
    exp_m = np.maximum(
        np.asarray(
            person("medicaid_ltss_medically_needy_expenses", p_m), dtype=np.float64
        ),
        0.0,
    )
    surplus_m = np.maximum(gross_m - ssi_m - shelt_m - pna_m - fam_m - exp_m, 0.0)
    exp_cap_m = np.asarray(
        person("mo_medicaid_ltss_continuous_eligibility_surplus_cap", p_m),
        dtype=np.float64,
    )
    surplus_m = np.where(exp_cap_m >= 0.0, np.minimum(surplus_m, exp_cap_m), surplus_m)
    mid_m = np.asarray(
        person("mo_medicaid_ltss_entered_facility_after_first_of_month", p_m),
        dtype=bool,
    )
    coc_m = np.where(
        hosp_m,
        0.0,
        np.maximum(
            np.asarray(person("medicaid_ltss_cost_of_care", p_m), dtype=np.float64),
            0.0,
        ),
    )
    eff_s_m = np.where(mid_m, 0.0, surplus_m)
    qual_m = (
        in_mo_child
        & cat_ok_m
        & au_ok_m
        & (~hosp_m)
        & (~mo_short_deem_m)
        & res_ok_m
        & he_ok_m
        & (np.round(eff_s_m, 6) <= np.round(coc_m, 6))
    )
    return qual_m, surplus_m, mid_m


def _mo_cec_age_eligible(person, period, branch_name="default"):
    """Approved SPA MO-24-0001 § B.1 (p. 8): CEC protects children under age 19
    and extends through the last day of the calendar month in which the child
    turns 19 — even when the prior month omits explicit monthly_age (e.g., May
    18.88 -> July 19.04 passes, August 19.12 fails)."""
    from policyengine_us.tools.ltss_mn_inputs import compute_ltss_month_age

    prev_p = period.offset(-1, "month")
    cur_age, _ = compute_ltss_month_age(
        person, period, branch_name=branch_name, calendar_month_attainment=True
    )
    prev_age, _ = compute_ltss_month_age(
        person,
        prev_p,
        branch_name=branch_name,
        calendar_month_attainment=True,
    )
    sim_ma = getattr(person, "simulation", None)
    ma_h = person.get_holder("monthly_age") if sim_ma is not None else None
    ma_in_ps = (
        set(ma_h.get_input_periods(branch_name=branch_name))
        if ma_h is not None
        else set()
    )
    # Batch 13 R18 P1 #6: Resolve explicit monthly_age presence PER PERSON so an
    # unrelated person's June monthly_age never disables a child's birthday-month
    # rule, AND include exact `cur_age >= 19.0` (e.g. exact 19.0 in July).
    from policyengine_core import periods as _pe_mo_ma

    def _ma_row_explicit(tp_m):
        if not any(p_i.contains(tp_m) for p_i in ma_in_ps):
            return np.zeros(person.count, dtype=bool)
        if (
            sim_ma is not None
            and "medicaid_ltss_monthly_age_explicit_marker"
            in sim_ma.tax_benefit_system.variables
        ):
            _mk_ma_h = person.get_holder("medicaid_ltss_monthly_age_explicit_marker")
            if _mk_ma_h is not None and any(
                p_m.contains(tp_m)
                for p_m in _mk_ma_h.get_input_periods(branch_name=branch_name)
            ):
                _mk_ma_arr = np.asarray(
                    person("medicaid_ltss_monthly_age_explicit_marker", tp_m),
                    dtype=bool,
                )
                if np.any(_mk_ma_arr):
                    return _mk_ma_arr
        if ma_h is not None:
            _rec_ma = getattr(ma_h, "_ltss_set_inputs", None)
            if _rec_ma and any(
                isinstance(bp, tuple)
                and len(bp) >= 2
                and bp[0] in {branch_name, "default"}
                and bp[1].contains(tp_m)
                for bp in _rec_ma
            ):
                return np.ones(person.count, dtype=bool)
        _sit_ma = (
            getattr(sim_ma, "situation_input", None) if sim_ma is not None else None
        )
        _b_ma = (
            getattr(sim_ma, "_ltss_builder_monthly_age_input", None)
            if sim_ma is not None
            else None
        )
        _b_ord_ma = (
            getattr(sim_ma, "_ltss_builder_people_order", None)
            if sim_ma is not None
            else None
        )
        if _sit_ma is None and _b_ma is None and sim_ma is not None:
            _anc_ma = getattr(sim_ma, "parent_branch", None)
            _seen_ma = {id(sim_ma)}
            while _anc_ma is not None and id(_anc_ma) not in _seen_ma:
                _seen_ma.add(id(_anc_ma))
                _cs_m = getattr(_anc_ma, "situation_input", None)
                if isinstance(_cs_m, dict):
                    _sit_ma = _cs_m
                    break
                _cb_m = getattr(_anc_ma, "_ltss_builder_monthly_age_input", None)
                if isinstance(_cb_m, dict):
                    _b_ma = _cb_m
                    _b_ord_ma = getattr(_anc_ma, "_ltss_builder_people_order", None)
                    break
                _anc_ma = getattr(_anc_ma, "parent_branch", None)
        if isinstance(_sit_ma, dict) and isinstance(_sit_ma.get("people"), dict):
            _pk_ma = list(_sit_ma["people"].keys())

            def _get_mm_m(_k):
                _pd = _sit_ma["people"].get(_k)
                return _pd.get("monthly_age") if isinstance(_pd, dict) else None

        elif isinstance(_b_ma, dict) and _b_ord_ma:
            _pk_ma = list(_b_ord_ma)

            def _get_mm_m(_k):
                return _b_ma.get(_k)

        else:
            _pk_ma = None
        if _pk_ma and (person.count % len(_pk_ma)) == 0:
            _fl_ma = []
            for _pid_m in _pk_ma:
                _mm_m = _get_mm_m(_pid_m)
                _hit_m = False
                if isinstance(_mm_m, dict):
                    for _mk_m, _mv_m in _mm_m.items():
                        if _mv_m is None:
                            continue
                        try:
                            if _pe_mo_ma.period(str(_mk_m)).contains(tp_m):
                                _hit_m = True
                                break
                        except Exception:
                            pass
                elif _mm_m is not None:
                    _hit_m = True
                _fl_ma.append(_hit_m)
            _bm_ma = np.asarray(_fl_ma, dtype=bool)
            if np.any(_bm_ma):
                _rep_ma = person.count // len(_pk_ma)
                return np.tile(_bm_ma, _rep_ma) if _rep_ma > 1 else _bm_ma
        return np.ones(person.count, dtype=bool)

    cur_ma_exp = _ma_row_explicit(period)
    prev_ma_exp = _ma_row_explicit(prev_p)
    # Batch 13 R19 P1 #7 (Approved SPA MO-24-0001 § B.1): Once a person has
    # explicitly attained age 19 in an earlier month (e.g. monthly_age:
    # {"2026-07": 19.0} with annual age: {2026: 18} and omitted August
    # monthly_age), omitting monthly_age in a later month cannot revert them
    # below 19 and restore continuous eligibility.
    already_19_prior = np.zeros(person.count, dtype=bool)
    proj_prev_under_19 = np.zeros(person.count, dtype=bool)
    for _mp_prev in ma_in_ps:
        if _mp_prev.stop < period.start:
            _mp_exp = _ma_row_explicit(_mp_prev)
            if np.any(_mp_exp):
                _mp_arr = np.asarray(person("monthly_age", _mp_prev), dtype=np.float64)
                _months_to_prev = (prev_p.start.year - _mp_prev.start.year) * 12 + (
                    prev_p.start.month - _mp_prev.start.month
                )
                _proj_prev_age = _mp_arr + (_months_to_prev / 12.0)
                already_19_prior |= _mp_exp & (_proj_prev_age >= (19.0 - 1e-5))
                proj_prev_under_19 |= _mp_exp & (_proj_prev_age < (19.0 - 1e-5))
    turned_19_this_mo = (
        (~already_19_prior)
        & (cur_age >= 19.0)
        & (cur_age < 20.0)
        & (
            ((prev_age < 19.0) & ((~cur_ma_exp) | prev_ma_exp))
            | (proj_prev_under_19 & (~cur_ma_exp))
            | (
                cur_ma_exp
                & (~prev_ma_exp)
                & (cur_age >= 19.0)
                & (cur_age < (19.0 + (1.0 / 12.0) - 1e-6))
            )
        )
    )
    return ((cur_age < 19.0) & (~already_19_prior)) | turned_19_this_mo


def mo_child_has_active_cec(person, period, parameters):
    """Return True where a Missouri institutional child (< 19, or in the month
    they turn 19 per Approved SPA MO-24-0001 § B.1) is inside an established
    12-month continuous-eligibility period (42 C.F.R. § 435.926(d); MO DSS
    § 0815.030.20) so an ordinary resource increase cannot end coverage."""
    from policyengine_us.tools.ltss_mn_inputs import compute_ltss_month_age

    state = person.household("state_code", period)
    states = state.possible_values
    setting = person("medicaid_ltss_setting", period)
    settings = setting.possible_values
    sim = getattr(person, "simulation", None)
    bn = getattr(sim, "branch_name", "default")
    # Approved SPA MO-24-0001 § B.1 (p. 8): CEC extends through the last day
    # of the calendar month in which the child turns 19 (including fractional
    # monthly_age such as May 18.88 -> July 19.04 -> Aug 19.12 even without an
    # explicit June monthly_age input — Batch 13 R17 P1 #7).
    cec_age_ok = _mo_cec_age_eligible(person, period, branch_name=bn)
    cand = (state == states.MO) & (setting == settings.INSTITUTIONAL) & cec_age_ok
    if not np.any(cand):
        return np.zeros(person.count, dtype=bool)
    explicit_cap = np.asarray(
        person("mo_medicaid_ltss_continuous_eligibility_surplus_cap", period),
        dtype=np.float64,
    )
    has_exp_cap = cand & (explicit_cap >= 0.0)
    set_h = person.get_holder("medicaid_ltss_setting") if sim is not None else None
    set_in_ps = (
        set(set_h.get_input_periods(branch_name=bn)) if set_h is not None else set()
    )
    min_set_p = min(set_in_ps) if set_in_ps else None
    spell_len = np.zeros(person.count, dtype=np.int64)
    still = cand.copy()
    _max_walk_c = 240
    if min_set_p is not None:
        _span_c = (
            (period.start.year - min_set_p.start.year) * 12
            + (period.start.month - min_set_p.start.month)
            + 1
        )
        _max_walk_c = max(1, min(int(_span_c), 240))
    for off in range(1, _max_walk_c + 1):
        if not np.any(still):
            break
        p_off = period.offset(-off, "month")
        if min_set_p is not None and p_off < min_set_p:
            break
        st_off = person.household("state_code", p_off)
        s_off = person("medicaid_ltss_setting", p_off)
        in_l = still & (st_off == states.MO) & (s_off == settings.INSTITUTIONAL)
        spell_len = np.where(in_l, off, spell_len)
        still = in_l
    max_len = int(np.max(spell_len)) if person.count > 0 else 0
    rem = np.zeros(person.count, dtype=np.int64)
    for off in range(max_len, 0, -1):
        step_act = cand & (spell_len >= off)
        if not np.any(step_act):
            continue
        p_m = period.offset(-off, "month")
        in_win = step_act & (rem > 0)
        need_q = step_act & (~in_win)
        if p_m.start.year < 2024:
            # CMS SHO 25-001 p. 8 (Batch 13 R16 P1 #8): Mandatory 12-month CE
            # took effect Jan 1, 2024 for children already enrolled on Jan 1,
            # 2024 for the remainder of their current 12-month eligibility
            # period. Prior to 2024, an ineligible month terminated coverage
            # (resetting rem to 0), whereas continuous eligibility through
            # Dec 2023 carries the remaining months into 2024.
            pre_q, _, _ = _mo_pre2026_month_qual_and_surplus(
                person, p_m, parameters, branch_name=bn
            )
            unw_pre = np.asarray(
                person("mo_medicaid_ltss_pre_2024_unwinding_enrolled", p_m),
                dtype=bool,
            )
            keep_pre = in_win & (pre_q | unw_pre)
            # Batch 13 R18 P1 #7 (CMS SHO 25-001 p. 8): Pre-2024 unwinding
            # enrollment keeps an existing pre-2024 eligibility window alive,
            # but NEVER opens a new 12-month CEC period without a qualifying
            # determination/renewal (`pre_q`).
            open_pre = need_q & pre_q
            rem = np.where(keep_pre, rem - 1, np.where(open_pre, 11, 0))
            continue
        new_q = np.zeros(person.count, dtype=bool)
        if np.any(need_q):
            if p_m.start.year < 2026:
                pre_q, _, _ = _mo_pre2026_month_qual_and_surplus(
                    person, p_m, parameters, branch_name=bn
                )
                new_q = need_q & pre_q
            else:
                pw_m = person("medicaid_ltss_financial_pathway", p_m)
                age_m, _ = compute_ltss_month_age(
                    person, p_m, branch_name=bn, calendar_month_attainment=True
                )
                res_m = np.asarray(
                    person("medicaid_ltss_csra_resource_eligible", p_m), dtype=bool
                )
                he_m = np.asarray(
                    person("medicaid_ltss_home_equity_eligible", p_m), dtype=bool
                )
                inc_m = np.asarray(
                    person("is_medicaid_ltss_income_eligible", p_m), dtype=bool
                )
                new_q = (
                    need_q
                    & (pw_m == pw_m.possible_values.INSTITUTIONAL_MEDICALLY_NEEDY)
                    & (age_m < 19)
                    & res_m
                    & he_m
                    & inc_m
                )
        rem = np.where(in_win, rem - 1, np.where(new_q, 11, 0))
    return has_exp_cap | (cand & (rem > 0))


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
                use_ind_d = np.ones(person.count, dtype=bool)
                if np.any(ind_mk):
                    use_ind_d = ind_mk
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
            use_ci_d = np.ones(person.count, dtype=bool)
            if np.any(ci_mk):
                use_ci_d = ci_mk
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
            use_m = np.ones(person.count, dtype=bool)
            if np.any(mk):
                use_m = mk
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
            use_m = np.ones(person.count, dtype=bool)
            if np.any(mk):
                use_m = mk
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
    vt_mmmna = np.zeros(person.count, dtype=np.float64)
    if include_mmmna and np.any(vt_has_cs):
        vt_mmmna = _hi_recover_cents64(max_(person("medicaid_ltss_mmmna", period), 0))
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
    vt_joint_res64_ret = np.zeros(person.count, dtype=np.float64)
    if np.any(vt_is_cpl):
        vt_joint_res64_ret = vt_joint_res64_out
    return {
        "vt_is_cpl": vt_is_cpl,
        "vt_choose_ind": vt_choose_ind,
        "vt_eff_cpl": eff_cpl,
        "vt_eff_gross64": np.where(eff_cpl, cpl_gross64, ind_gross64),
        "vt_eff_special_limit64": np.where(eff_cpl, vt_sil_cpl, vt_sil_ind),
        "vt_special_ok": np.where(eff_cpl, cpl_special_ok, ind_special_ok),
        "vt_mn_ok": np.where(eff_cpl, cpl_mn_ok, ind_mn_ok),
        "vt_own_res64": vt_own_res64_out,
        "vt_joint_res64": vt_joint_res64_ret,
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
        "$65 + IRWE + 1/2 earned, excluding state/local needs-based "
        "assistance per 20 CFR § 416.1124(c)(2), less medical expenses and "
        "cost of care against Virginia's Group I/II/III monthly limits or "
        "Pennsylvania's $2,550 six-month MNO limit ($425/month over a 1-6 "
        "month prospective or retroactive+prospective budget period under "
        "CMS-approved PA State Plan Supplement 1 to Attachment 2.6-A TN No. "
        "90-01, PA DHS published schedule, and 55 Pa. Code § 181.14))."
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
        from policyengine_us.tools.ltss_mn_inputs import ltss_setting_at

        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        setting = ltss_setting_at(person, period)
        settings = setting.possible_values
        pathway = person("medicaid_ltss_financial_pathway", period)
        pathways = pathway.possible_values
        income = person("medicaid_ltss_countable_income", period)
        ci_override = person("medicaid_ltss_countable_income_override", period)
        ci_override_res = person(
            "medicaid_ltss_countable_income_override_precision_residual", period
        )
        ci_direct_res = person(
            "medicaid_ltss_countable_income_precision_residual", period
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

        si_branch = getattr(person.simulation, "branch_name", "default")
        si_countable_h = (
            person.get_holder("medicaid_ltss_countable_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        ci_direct_input_si = (
            si_countable_h is not None
            and period in si_countable_h.get_input_periods(branch_name=si_branch)
        )
        ci_reformed_si = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

            ci_reformed_si = _is_var_reformed(
                person.simulation.tax_benefit_system,
                "medicaid_ltss_countable_income",
                period_obj=period,
            )
        direct_income_cents = (
            _with_residual64(income, ci_direct_res)
            if ci_direct_input_si
            else _recover_cents(income)
        )
        from policyengine_us.tools.ltss_mn_inputs import (
            eval_reformed_sparse_var_core,
            is_var_inactive,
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
        _base_cap_inc = direct_income_cents
        if _reformed_cap_ci is not None:
            _base_cap_inc = np.where(_b10_cap_st, _reformed_cap_ci, _base_cap_inc)
        elif _reformed_cap_ind is not None:
            _base_cap_inc = np.where(_b10_cap_st, _reformed_cap_ind, _base_cap_inc)
        if ci_reformed_si and _reformed_cap_ci is None and _reformed_cap_ind is None:
            income_cents = direct_income_cents
        else:
            income_cents = np.where(
                (ci_override >= 0)
                & (not _ci_abol_cap)
                & (~(ci_reformed_si & ~_b10_cap_st)),
                _with_residual64(ci_override, ci_override_res),
                _base_cap_inc,
            )
        limit_cents = _recover_cents(special_income_limit)
        # Preserve exact float64 individual countable income for sub-cent
        # annual/12 boundaries (e.g., GA $2,981.99993625 < $2,982 or IN
        # $2,982.00006833 > $2,982) when medicaid_ltss_countable_income and
        # medicaid_ltss_individual_countable_income are unmodified baseline
        # formulas without direct overrides.
        sim = getattr(person, "simulation", None)
        branch_name = getattr(sim, "branch_name", "default")
        use_exact_ind_64 = False
        if sim is not None:
            from policyengine_us.system import system as _baseline_system

            def _unmodified_no_direct_input(vname):
                h = person.get_holder(vname)
                if h is not None and period in h.get_input_periods(
                    branch_name=branch_name
                ):
                    return False
                v_obj = sim.tax_benefit_system.variables.get(vname)
                b_obj = _baseline_system.variables.get(vname)
                if v_obj is None or b_obj is None:
                    return False
                if getattr(v_obj, "is_neutralized", False) or getattr(
                    v_obj, "is_deleted", False
                ):
                    return False
                try:
                    ab = parameters(period).gov.abolitions
                    if vname in ab and bool(ab[vname]):
                        return False
                except Exception:
                    pass
                vf = v_obj.get_formula(period)
                bf = b_obj.get_formula(period)
                v_end = getattr(v_obj, "end", None)
                b_end = getattr(b_obj, "end", None)
                if v_end != b_end:
                    p_start = str(period.start)
                    if (v_end is not None and str(v_end) < p_start) != (
                        b_end is not None and str(b_end) < p_start
                    ):
                        return False
                if (
                    getattr(v_obj, "defined_for", None)
                    != getattr(b_obj, "defined_for", None)
                    or getattr(v_obj, "default_value", None)
                    != getattr(b_obj, "default_value", None)
                    or getattr(v_obj, "adds", None) != getattr(b_obj, "adds", None)
                    or getattr(v_obj, "subtracts", None)
                    != getattr(b_obj, "subtracts", None)
                ):
                    return False
                return vf is bf or (
                    vf is not None
                    and bf is not None
                    and getattr(vf, "__code__", None) == getattr(bf, "__code__", None)
                )

            use_exact_ind_64 = _unmodified_no_direct_input(
                "medicaid_ltss_countable_income"
            ) and _unmodified_no_direct_input(
                "medicaid_ltss_individual_countable_income"
            )
        if use_exact_ind_64:
            au_size = person("medicaid_ltss_assistance_unit_size", period)
            if np.any(au_size == 1):
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_individual_countable_income import (
                    _compute_individual_income_and_id_non_fsi_cp,
                )

                exact_ind_64, _ = _compute_individual_income_and_id_non_fsi_cp(
                    person, period, parameters
                )
                income_cents = where(
                    (au_size == 1) & (ci_override < 0), exact_ind_64, income_cents
                )
        ms_acute_only_hospital = person(
            "medicaid_ltss_is_hospital_inpatient", period
        ) & person("ms_medicaid_ltss_is_acute_care_only_hospital_stay", period)
        ms_valid_non_hospital_income_trust = (
            (state == states.MS)
            & ~ms_acute_only_hospital
            & person("ms_medicaid_ltss_has_valid_income_trust", period)
        )
        special_income_eligible = (
            where(
                (state == states.GA) | (state == states.MS) | (state == states.WY),
                np.round(income_cents, 9) < np.round(limit_cents, 9),
                np.round(income_cents, 9) <= np.round(limit_cents, 9),
            )
            | ms_valid_non_hospital_income_trust
        )

        medically_needy_expenses = _recover_cents(
            person("medicaid_ltss_medically_needy_expenses", period)
        )
        cost_of_care = _recover_cents(person("medicaid_ltss_cost_of_care", period))
        wa_mn_level = float(p.wa.medically_needy.income_level)
        washington_institutional_mn_eligible = (setting == settings.INSTITUTIONAL) & (
            np.round(np.maximum(income_cents - medically_needy_expenses, 0.0), 9)
            <= np.round(cost_of_care, 9)
        )
        washington_hcbs_mn_eligible = (setting == settings.HCBS) & (
            np.round(
                np.maximum(
                    income_cents - medically_needy_expenses - cost_of_care,
                    0.0,
                ),
                9,
            )
            <= np.round(wa_mn_level, 9)
        )
        # Virginia (DMAS M1460.611, M1460.710; M00 Income Charts p. 20) and
        # Pennsylvania (62 P.S. § 442.1; 42 C.F.R. § 435.831(a)(1), (b)(2);
        # 55 Pa. Code §§ 181.1(b), 181.11(c), 181.14, 181.131-.132; Approved PA
        # State Plan Attachment 2.6-A p. 44; PA LTC Handbook 468.22 & 468
        # Appendix A) SSI-related ABD Medically Needy spenddown:
        # - Apply SSI disregards (student earned income exclusion under 20 CFR
        #   § 416.1112(c)(3) in VA, $20 general to eligible unearned then
        #   earned, $65 + IRWE + 1/2 earned) to countable gross income
        #   (excluding VA Aid & Attendance, federal excluded non-income, and
        #   wholly state/local needs-based assistance per 20 CFR § 416.1124(c)(2)
        #   in both VA and PA).
        # - VA tests each monthly budget against the applicant's locality-group
        #   monthly limit (DMAS M1460.410, M1460.710).
        # - PA tests the mandatory six-month spenddown period (or a shortened
        #   period only when pa_medicaid_ltss_mno_shortened_budget_permitted is
        #   True, e.g., death during the budget period per 62 P.S. § 442.1(c) &
        #   55 Pa. Code § 181.1(b)) against the sum of monthly MNO limits
        #   ($2,550 for 6 months / $425/month in 2026 under PA State Plan TN 90-01).
        branch_name = getattr(person.simulation, "branch_name", "default")

        def _ssa_month_age(
            p_target, day_before_rule=True, through_attainment_month=False
        ):
            """Compute birthday-month-aware age at p_target.

            With day_before_rule=True (default), applies SSA's 20 CFR
            § 416.120(c)(4) / POMS GN 00302.400 day-before attainment rule
            (a 2nd-of-month birthday attains age on the 1st, e.g. age-65 BWE
            cutoff). When through_attainment_month=True (SSA student earned
            income exclusion, POMS SI 00820.510), eligibility continues through
            the calendar month of attainment so a 2nd-of-month birthday (attaining
            on the 1st) retains eligibility through that month while a 1st-of-month
            birthday (attaining on the last day of the prior month) does not
            (day_cutoff=1). With day_before_rule=False (VA DMAS M0310.105),
            calendar-birthday attainment likewise uses day_cutoff=1."""
            yr_t = p_target.this_year
            base_age = person("age", yr_t)
            by_exp_t = np.asarray(
                person("medicaid_ltss_birth_year_explicit_marker", yr_t), dtype=bool
            )
            has_by_row = np.zeros_like(base_age, dtype=bool)
            if np.any(by_exp_t):
                by_v = person("birth_year", yr_t)
                has_by_row = by_exp_t & (by_v > 0)
                base_age = np.where(has_by_row, p_target.start.year - by_v, base_age)
            bm_v = person("social_security_birth_month", yr_t)
            bd_v = person("social_security_birth_day", yr_t)
            has_bm = (bm_v > 0) | has_by_row
            eff_bm = np.where(bm_v > 0, bm_v, 7)
            eff_bd = np.where(bm_v > 0, np.where(bd_v > 0, bd_v, 15), 1)
            cm = p_target.start.month
            day_cutoff = 2 if (day_before_rule and not through_attainment_month) else 1
            before_attained = (cm < eff_bm) | ((cm == eff_bm) & (eff_bd > day_cutoff))
            return np.where(has_bm & before_attained, base_age - 1, base_age)

        def _abd_mn_month_balance(
            target_period, in_budget_mask=None, budget_start_period=None
        ):
            ssi_ex = parameters(target_period).gov.ssa.ssi.income.exclusions
            st_t = person.household("state_code", target_period)
            st_vals = st_t.possible_values
            dir_e = person("medicaid_ltss_gross_earned_income_override", target_period)
            dir_e_res = person(
                "medicaid_ltss_gross_earned_income_override_precision_residual",
                target_period,
            )
            ge_direct_res = person(
                "medicaid_ltss_gross_earned_income_precision_residual",
                target_period,
            )
            dir_u = person(
                "medicaid_ltss_gross_unearned_income_override", target_period
            )
            dir_u_res = person(
                "medicaid_ltss_gross_unearned_income_override_precision_residual",
                target_period,
            )
            gu_direct_res = person(
                "medicaid_ltss_gross_unearned_income_precision_residual",
                target_period,
            )
            rep_e_res = person(
                "medicaid_ltss_reported_gross_earned_income_precision_residual",
                target_period,
            )
            rep_u_res = person(
                "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                target_period,
            )
            ge_h = (
                person.get_holder("medicaid_ltss_gross_earned_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            gu_h = (
                person.get_holder("medicaid_ltss_gross_unearned_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            ge_reformed = False
            gu_reformed = False
            if getattr(person, "simulation", None) is not None:
                from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

                ge_reformed = _is_var_reformed(
                    person.simulation.tax_benefit_system,
                    "medicaid_ltss_gross_earned_income",
                    period_obj=target_period,
                )
                gu_reformed = _is_var_reformed(
                    person.simulation.tax_benefit_system,
                    "medicaid_ltss_gross_unearned_income",
                    period_obj=target_period,
                )
            ge_direct_in = ge_h is not None and target_period in ge_h.get_input_periods(
                branch_name=branch_name
            )
            gu_direct_in = gu_h is not None and target_period in gu_h.get_input_periods(
                branch_name=branch_name
            )
            use_ov_e = (dir_e >= 0) & (not ge_reformed)
            use_ov_u = (dir_u >= 0) & (not gu_reformed)
            has_direct_e = use_ov_e | ge_direct_in
            has_direct_u = use_ov_u | gu_direct_in
            eff_e_res = np.where(
                use_ov_e,
                dir_e_res,
                np.where(ge_direct_in, ge_direct_res, rep_e_res),
            )
            eff_u_res = np.where(
                use_ov_u,
                dir_u_res,
                np.where(gu_direct_in, gu_direct_res, rep_u_res),
            )
            qit_e = person("medicaid_ltss_qit_adjusted_earned_income", target_period)
            qit_u = person("medicaid_ltss_qit_adjusted_unearned_income", target_period)
            rep_e_val = person(
                "medicaid_ltss_reported_gross_earned_income", target_period
            )
            rep_u_val = person(
                "medicaid_ltss_reported_gross_unearned_income", target_period
            )
            src_e_f32 = np.where(
                has_direct_e,
                np.where(
                    use_ov_e,
                    np.asarray(dir_e, dtype=np.float32),
                    np.asarray(
                        person("medicaid_ltss_gross_earned_income", target_period),
                        dtype=np.float32,
                    ),
                ),
                np.asarray(rep_e_val, dtype=np.float32),
            )
            src_u_f32 = np.where(
                has_direct_u,
                np.where(
                    use_ov_u,
                    np.asarray(dir_u, dtype=np.float32),
                    np.asarray(
                        person("medicaid_ltss_gross_unearned_income", target_period),
                        dtype=np.float32,
                    ),
                ),
                np.asarray(rep_u_val, dtype=np.float32),
            )

            def _is_unmodified_baseline(var_name, p_check):
                sim_c = getattr(person, "simulation", None)
                if sim_c is None:
                    return True
                from policyengine_us.system import system as _baseline_system

                v_obj = sim_c.tax_benefit_system.variables.get(var_name)
                b_obj = _baseline_system.variables.get(var_name)
                if v_obj is None or b_obj is None:
                    return False
                if (
                    getattr(v_obj, "is_neutralized", False)
                    or getattr(v_obj, "is_deleted", False)
                    or getattr(v_obj, "adds", None) != getattr(b_obj, "adds", None)
                    or getattr(v_obj, "subtracts", None)
                    != getattr(b_obj, "subtracts", None)
                ):
                    return False
                v_fn = v_obj.get_formula(p_check)
                b_fn = b_obj.get_formula(p_check)
                return v_fn is b_fn or (
                    v_fn is not None
                    and b_fn is not None
                    and getattr(v_fn, "__code__", None)
                    == getattr(b_fn, "__code__", None)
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
            qit_e_direct_in = qit_e_h is not None and (
                target_period in qit_e_h.get_input_periods(branch_name=branch_name)
            )
            qit_u_direct_in = qit_u_h is not None and (
                target_period in qit_u_h.get_input_periods(branch_name=branch_name)
            )
            sim_q = getattr(person, "simulation", None)
            from policyengine_us.tools.ltss_mn_inputs import (
                SPARSE_EXPLICIT_MARKER_MAP as _SPARSE_MK_MAP,
            )

            def _sparse_row_mask(var_nm, default_flag):
                if not default_flag or sim_q is None:
                    return np.full(person.count, bool(default_flag), dtype=bool)
                mk_nm = _SPARSE_MK_MAP.get(var_nm)
                if mk_nm is None or mk_nm not in sim_q.tax_benefit_system.variables:
                    return np.full(person.count, True, dtype=bool)
                mk_h = sim_q.get_holder(mk_nm)
                if mk_h is None or target_period not in set(
                    mk_h.get_input_periods(branch_name=branch_name)
                ):
                    return np.full(person.count, True, dtype=bool)
                mk_arr = mk_h.get_array(target_period, branch_name=branch_name)
                if mk_arr is None:
                    return np.full(person.count, True, dtype=bool)
                bm = np.asarray(mk_arr, dtype=bool)
                if person.count == bm.shape[0]:
                    return bm
                if bm.shape[0] > 0 and person.count % bm.shape[0] == 0:
                    return np.tile(bm, person.count // bm.shape[0])
                return np.full(person.count, True, dtype=bool)

            qit_e_row_direct = _sparse_row_mask(
                "medicaid_ltss_qit_adjusted_earned_income", qit_e_direct_in
            )
            qit_u_row_direct = _sparse_row_mask(
                "medicaid_ltss_qit_adjusted_unearned_income", qit_u_direct_in
            )
            qit_e_unmod = (
                (~qit_e_row_direct)
                & _is_unmodified_baseline(
                    "medicaid_ltss_qit_adjusted_earned_income", target_period
                )
                & (
                    ge_direct_in
                    or _is_unmodified_baseline(
                        "medicaid_ltss_gross_earned_income", target_period
                    )
                )
            )
            qit_u_unmod = (
                (~qit_u_row_direct)
                & _is_unmodified_baseline(
                    "medicaid_ltss_qit_adjusted_unearned_income", target_period
                )
                & (
                    gu_direct_in
                    or _is_unmodified_baseline(
                        "medicaid_ltss_gross_unearned_income", target_period
                    )
                )
            )
            qit_e_matches_src = qit_e_unmod & (
                np.asarray(qit_e, dtype=np.float32) == src_e_f32
            )
            qit_u_matches_src = qit_u_unmod & (
                np.asarray(qit_u, dtype=np.float32) == src_u_f32
            )
            # In VA and PA (no QIT), preserve float64 precision from reported or
            # directly supplied gross inputs above $131,072 ONLY when QIT-adjusted
            # income is unmodified baseline matching the source float32 input.
            mn_earned = np.where(
                ((st_t == st_vals.VA) | (st_t == st_vals.PA))
                & (eff_e_res != 0)
                & qit_e_matches_src,
                np.maximum(_with_residual64(qit_e, eff_e_res), 0.0),
                _recover_cents(max_(qit_e, 0)),
            )
            mn_unearned_gross = np.where(
                ((st_t == st_vals.VA) | (st_t == st_vals.PA))
                & (eff_u_res != 0)
                & qit_u_matches_src,
                np.maximum(_with_residual64(qit_u, eff_u_res), 0.0),
                _recover_cents(max_(qit_u, 0)),
            )
            mn_va_aa = _recover_cents(
                max_(
                    person("medicaid_ltss_va_aid_and_attendance_income", target_period),
                    0,
                )
            )
            mn_fed_non_inc = _recover_cents(
                max_(person("medicaid_ltss_excluded_non_income", target_period), 0)
            )
            # Social Security Act § 1612(b)(23) (42 U.S.C. § 1382a(b)(23)),
            # 20 CFR § 416.1124(c)(22), & 42 CFR § 435.831(b)(2): federal SSI
            # methodology excludes interest and dividends earned on countable
            # resources from unearned income in BOTH Pennsylvania (governing
            # over 55 Pa. Code § 181.101; see us-pa:medicaid-ltss-interest-income-exclusion)
            # and Virginia (12VAC30-40-100 & VA State Plan Att. 2.6-A pp. 7a, 9,
            # and 10, governing over DMAS M0830.500; see
            # us-va:medicaid-ltss-interest-and-dividend-income-exclusion)
            # ABD medically needy spenddown budgets. Countable interest on
            # § 1382b(a)-excluded resources (e.g. installment note on excluded
            # home per 20 CFR § 416.1212(h)) is retained via
            # medicaid_ltss_countable_interest_and_dividend_income.
            ssi_int_div_state = (st_t == st_vals.PA) | (st_t == st_vals.VA)
            ssi_u_direct_in = False
            ssi_u_reformed = False
            ssi_u_includes_interest = True
            ssi_u_includes_dividend = True
            int_v_direct_row = np.zeros(person.count, dtype=bool)
            div_v_direct_row = np.zeros(person.count, dtype=bool)
            from collections import Counter

            _net_ssi_u = Counter()
            _active_ssi_u_sources = set()
            _active_ssi_u_subtracts = set()
            _ssi_u_declarative_only = False
            sim_chk = getattr(person, "simulation", None)
            if sim_chk is not None:
                ssi_u_h = person.get_holder("ssi_unearned_income")
                if ssi_u_h is not None and target_period.this_year in (
                    ssi_u_h.get_input_periods(branch_name=branch_name)
                ):
                    ssi_u_direct_in = True
                from policyengine_us.system import system as _b8_base_sys

                _su_v = sim_chk.tax_benefit_system.variables.get("ssi_unearned_income")
                _su_b = _b8_base_sys.variables.get("ssi_unearned_income")
                if _su_v is None or _su_b is None:
                    ssi_u_reformed = True
                else:
                    _su_fn = _su_v.get_formula(target_period.this_year)
                    _su_bfn = _su_b.get_formula(target_period.this_year)
                    _su_adds = getattr(_su_v, "adds", None)
                    _su_badds = getattr(_su_b, "adds", None)
                    ssi_u_reformed = (
                        getattr(_su_v, "is_neutralized", False)
                        or getattr(_su_v, "is_deleted", False)
                        or _su_adds != _su_badds
                        or getattr(_su_v, "subtracts", None)
                        != getattr(_su_b, "subtracts", None)
                        or getattr(_su_v, "defined_for", None)
                        != getattr(_su_b, "defined_for", None)
                        or getattr(_su_v, "default_value", None)
                        != getattr(_su_b, "default_value", None)
                        or (
                            _su_fn is not _su_bfn
                            and (
                                _su_fn is None
                                or _su_bfn is None
                                or getattr(_su_fn, "__code__", None)
                                != getattr(_su_bfn, "__code__", None)
                            )
                        )
                    )

                    # Determine from actual active sources (explicit adds list,
                    # parameter-path string, or gov.ssa.ssi.income.sources.unearned),
                    # netting any declarative subtracts, the exact interest &
                    # dividend variables included in gross SSI unearned income.
                    def _expand_decl_spec(spec, yr_p):
                        if spec is None:
                            return []
                        raw_items = (
                            [spec]
                            if isinstance(spec, str)
                            else list(spec)
                            if isinstance(spec, (list, tuple, set))
                            else []
                        )
                        out_items = []
                        for item in raw_items:
                            if isinstance(item, str) and "." in item:
                                try:
                                    node = parameters(yr_p)
                                    for part in item.split("."):
                                        node = getattr(node, part)
                                    if isinstance(node, (list, tuple, set)):
                                        out_items.extend(node)
                                    else:
                                        out_items.append(item)
                                except Exception:
                                    out_items.append(item)
                            else:
                                out_items.append(item)
                        return out_items

                    _su_subs = getattr(_su_v, "subtracts", None)
                    _expanded_ssi_u_subs = _expand_decl_spec(
                        _su_subs, target_period.this_year
                    )
                    _active_ssi_u_subtracts = set(_expanded_ssi_u_subs)
                    _su_abolished = False
                    try:
                        _ab_su = parameters(target_period.this_year).gov.abolitions
                        if "ssi_unearned_income" in _ab_su and bool(
                            _ab_su["ssi_unearned_income"]
                        ):
                            _su_abolished = True
                    except Exception:
                        pass
                    _ssi_u_declarative_only = False
                    _expanded_ssi_u_adds = []
                    if (
                        getattr(_su_v, "is_neutralized", False)
                        or getattr(_su_v, "is_deleted", False)
                        or _su_abolished
                    ):
                        _net_ssi_u = Counter()
                        _active_ssi_u_sources = set()
                    elif _su_fn is not None and (
                        _su_bfn is None
                        or getattr(_su_fn, "__code__", None)
                        != getattr(_su_bfn, "__code__", None)
                    ):
                        # Custom formula overrides declarative adds on ssi_unearned_income.
                        _net_ssi_u = Counter()
                        _active_ssi_u_sources = set()
                    elif isinstance(_su_adds, (str, list, tuple, set)):
                        _expanded_ssi_u_adds = _expand_decl_spec(
                            _su_adds, target_period.this_year
                        )
                        _net_ssi_u = Counter(_expanded_ssi_u_adds)
                        _net_ssi_u.subtract(Counter(_expanded_ssi_u_subs))
                        _active_ssi_u_sources = {
                            k for k, v in _net_ssi_u.items() if v > 0
                        }
                        _ssi_u_declarative_only = getattr(
                            _su_v, "defined_for", None
                        ) == getattr(_su_b, "defined_for", None) and getattr(
                            _su_v, "default_value", None
                        ) == getattr(_su_b, "default_value", None)
                    elif not ssi_u_reformed:
                        _expanded_ssi_u_adds = list(
                            parameters(
                                target_period.this_year
                            ).gov.ssa.ssi.income.sources.unearned
                        )
                        _net_ssi_u = Counter(_expanded_ssi_u_adds)
                        _net_ssi_u.subtract(Counter(_expanded_ssi_u_subs))
                        _active_ssi_u_sources = {
                            k for k, v in _net_ssi_u.items() if v > 0
                        }
                    else:
                        _net_ssi_u = Counter()
                        _active_ssi_u_sources = set()
                    _int_leaf_set = {
                        "interest_income",
                        "taxable_interest_income",
                        "tax_exempt_interest_income",
                    }
                    _div_leaf_set = {
                        "dividend_income",
                        "ordinary_dividend_income",
                        "qualified_dividend_income",
                        "non_qualified_dividend_income",
                    }
                    _cross_ent_int_terms = []
                    _cross_ent_div_terms = []
                    _cross_ent_combined_terms = []
                    if _net_ssi_u and sim_chk is not None:
                        _vars_ce = sim_chk.tax_benefit_system.variables

                        _ce_yr_months = tuple(
                            target_period.this_year.first_month.offset(m_i, "month")
                            for m_i in range(MONTHS_IN_YEAR)
                        )

                        def _ce_is_pure_leaf_alias(v_nm, leaf_set, _vis=frozenset()):
                            if v_nm in _vis:
                                return False
                            if v_nm in leaf_set:
                                return True
                            _vobj = _vars_ce.get(v_nm)
                            if _vobj is None or (
                                getattr(_vobj, "is_neutralized", False)
                                or getattr(_vobj, "is_deleted", False)
                                or getattr(_vobj, "defined_for", None) is not None
                                or getattr(_vobj, "subtracts", None)
                            ):
                                return False
                            if getattr(_vobj, "definition_period", None) == MONTH:
                                for _m_chk in _ce_yr_months:
                                    if _vobj.get_formula(_m_chk) is not None:
                                        return False
                                    _adds_m = _expand_decl_spec(
                                        getattr(_vobj, "adds", None), _m_chk
                                    )
                                    if not _adds_m or not all(
                                        _ce_is_pure_leaf_alias(
                                            _ch, leaf_set, _vis | {v_nm}
                                        )
                                        for _ch in _adds_m
                                    ):
                                        return False
                                return True
                            if _vobj.get_formula(target_period.this_year) is not None:
                                return False
                            _adds_l = _expand_decl_spec(
                                getattr(_vobj, "adds", None), target_period.this_year
                            )
                            return bool(_adds_l) and all(
                                _ce_is_pure_leaf_alias(_ch, leaf_set, _vis | {v_nm})
                                for _ch in _adds_l
                            )

                        def _collect_ce_int_div(
                            v_name,
                            sign_in,
                            ent_path,
                            _seen_ce,
                            _excl_mos=frozenset(),
                            from_monthly_parent=False,
                        ):
                            if v_name in _seen_ce:
                                return
                            _seen_ce = _seen_ce | {v_name}
                            if v_name in _int_leaf_set:
                                _cross_ent_int_terms.append(
                                    (
                                        sign_in,
                                        v_name,
                                        ent_path,
                                        _excl_mos,
                                        from_monthly_parent,
                                    )
                                )
                                return
                            if v_name in _div_leaf_set:
                                _cross_ent_div_terms.append(
                                    (
                                        sign_in,
                                        v_name,
                                        ent_path,
                                        _excl_mos,
                                        from_monthly_parent,
                                    )
                                )
                                return
                            _cv = _vars_ce.get(v_name)
                            if _cv is None:
                                return
                            _cv_is_mo = getattr(_cv, "definition_period", None) == MONTH
                            if (not _cv_is_mo) or (not from_monthly_parent):
                                try:
                                    _ab_ce = parameters(
                                        target_period.this_year
                                    ).gov.abolitions
                                    if v_name in _ab_ce and bool(_ab_ce[v_name]):
                                        return
                                except Exception:
                                    pass
                            if (
                                getattr(_cv, "is_neutralized", False)
                                or getattr(_cv, "is_deleted", False)
                                or getattr(_cv, "defined_for", None) is not None
                                or (
                                    (not _cv_is_mo)
                                    and (
                                        _cv.get_formula(target_period.this_year)
                                        is not None
                                    )
                                )
                            ):
                                return
                            _cv_ent = _cv.entity.key
                            _next_path = (
                                ent_path + (_cv_ent,)
                                if (not ent_path or ent_path[-1] != _cv_ent)
                                else ent_path
                            )
                            _ce_h = sim_chk.get_holder(v_name)
                            _ce_in_ps = set()
                            _ce_has_yr_in = False
                            if _ce_h is not None:
                                _ce_in_ps = set(
                                    _ce_h.get_input_periods(branch_name=branch_name)
                                ) & set(
                                    _ce_h.get_known_periods(branch_name=branch_name)
                                )
                                _ce_has_yr_in = any(
                                    target_period.this_year.contains(_ip)
                                    or _ip.contains(target_period.this_year)
                                    for _ip in _ce_in_ps
                                )
                            if _ce_has_yr_in:
                                if _ce_is_pure_leaf_alias(v_name, _int_leaf_set):
                                    _cross_ent_int_terms.append(
                                        (
                                            sign_in,
                                            v_name,
                                            _next_path,
                                            _excl_mos,
                                            from_monthly_parent,
                                        )
                                    )
                                    return
                                elif _ce_is_pure_leaf_alias(v_name, _div_leaf_set):
                                    _cross_ent_div_terms.append(
                                        (
                                            sign_in,
                                            v_name,
                                            _next_path,
                                            _excl_mos,
                                            from_monthly_parent,
                                        )
                                    )
                                    return
                                elif _ce_is_pure_leaf_alias(
                                    v_name, _int_leaf_set | _div_leaf_set
                                ):
                                    _cross_ent_combined_terms.append(
                                        (
                                            sign_in,
                                            v_name,
                                            _next_path,
                                            _excl_mos,
                                            from_monthly_parent,
                                        )
                                    )
                                    return
                                _ov_mos = _excl_mos | frozenset(
                                    _m_it
                                    for _m_it in _ce_yr_months
                                    if any(_ip.contains(_m_it) for _ip in _ce_in_ps)
                                )
                                if len(_ov_mos) >= MONTHS_IN_YEAR:
                                    return
                                _excl_mos = _ov_mos
                            if _cv_is_mo:
                                from collections import Counter, defaultdict

                                _mo_add_map = defaultdict(set)
                                _mo_sub_map = defaultdict(set)
                                _cv_is_stock = (
                                    getattr(_cv, "quantity_type", None)
                                    == QuantityType.STOCK
                                )
                                _iter_mos = (
                                    [_ce_yr_months[-1]]
                                    if (_cv_is_stock and not from_monthly_parent)
                                    else _ce_yr_months
                                )
                                for _m_it in _iter_mos:
                                    if _m_it in _excl_mos:
                                        continue
                                    _m_ab_ce = False
                                    try:
                                        _ab_mce = parameters(_m_it).gov.abolitions
                                        _m_ab_ce = v_name in _ab_mce and bool(
                                            _ab_mce[v_name]
                                        )
                                    except Exception:
                                        pass
                                    if _m_ab_ce or _cv.get_formula(_m_it) is not None:
                                        continue
                                    _add_occ = Counter()
                                    for _ca in _expand_decl_spec(
                                        getattr(_cv, "adds", None), _m_it
                                    ):
                                        _mo_add_map[(_ca, _add_occ[_ca])].add(_m_it)
                                        _add_occ[_ca] += 1
                                    _sub_occ = Counter()
                                    for _cs in _expand_decl_spec(
                                        getattr(_cv, "subtracts", None), _m_it
                                    ):
                                        _mo_sub_map[(_cs, _sub_occ[_cs])].add(_m_it)
                                        _sub_occ[_cs] += 1
                                _all_yr_mos = frozenset(_ce_yr_months)
                                for (_ca, _), _act_mos in _mo_add_map.items():
                                    _ca_v = _vars_ce.get(_ca)
                                    _ca_is_mo = (
                                        _ca_v is not None
                                        and getattr(_ca_v, "definition_period", None)
                                        == MONTH
                                    )
                                    _ca_is_ann_stock = (
                                        _ca_v is not None
                                        and not _ca_is_mo
                                        and getattr(_ca_v, "quantity_type", None)
                                        == QuantityType.STOCK
                                    )
                                    if _ca_is_mo:
                                        _ca_mult = 1.0
                                        _ca_excl = _all_yr_mos - _act_mos
                                    elif _ca_is_ann_stock:
                                        _ca_mult = float(len(_act_mos))
                                        _ca_excl = frozenset()
                                    else:
                                        # Annual flow added into a monthly variable is divided
                                        # by 12 per active month; evaluate the full annual child
                                        # and scale by len(_act_mos) / 12 instead of propagating
                                        # outer excluded months into nested monthly children.
                                        _ca_mult = float(len(_act_mos)) / float(
                                            MONTHS_IN_YEAR
                                        )
                                        _ca_excl = frozenset()
                                    _collect_ce_int_div(
                                        _ca,
                                        sign_in * _ca_mult,
                                        _next_path,
                                        _seen_ce,
                                        _ca_excl,
                                        from_monthly_parent=_ca_is_mo,
                                    )
                                for (_cs, _), _act_mos in _mo_sub_map.items():
                                    _cs_v = _vars_ce.get(_cs)
                                    _cs_is_mo = (
                                        _cs_v is not None
                                        and getattr(_cs_v, "definition_period", None)
                                        == MONTH
                                    )
                                    _cs_is_ann_stock = (
                                        _cs_v is not None
                                        and not _cs_is_mo
                                        and getattr(_cs_v, "quantity_type", None)
                                        == QuantityType.STOCK
                                    )
                                    if _cs_is_mo:
                                        _cs_mult = 1.0
                                        _cs_excl = _all_yr_mos - _act_mos
                                    elif _cs_is_ann_stock:
                                        _cs_mult = float(len(_act_mos))
                                        _cs_excl = frozenset()
                                    else:
                                        _cs_mult = float(len(_act_mos)) / float(
                                            MONTHS_IN_YEAR
                                        )
                                        _cs_excl = frozenset()
                                    _collect_ce_int_div(
                                        _cs,
                                        -sign_in * _cs_mult,
                                        _next_path,
                                        _seen_ce,
                                        _cs_excl,
                                        from_monthly_parent=_cs_is_mo,
                                    )
                            else:
                                for _ca in _expand_decl_spec(
                                    getattr(_cv, "adds", None), target_period.this_year
                                ):
                                    _collect_ce_int_div(
                                        _ca, sign_in, _next_path, _seen_ce, _excl_mos
                                    )
                                for _cs in _expand_decl_spec(
                                    getattr(_cv, "subtracts", None),
                                    target_period.this_year,
                                ):
                                    _collect_ce_int_div(
                                        _cs, -sign_in, _next_path, _seen_ce, _excl_mos
                                    )

                        for _kn, _kc in list(_net_ssi_u.items()):
                            if _kc == 0 or _kn in _int_leaf_set or _kn in _div_leaf_set:
                                continue
                            _kv = _vars_ce.get(_kn)
                            if _kv is not None:
                                _collect_ce_int_div(
                                    _kn, _kc, (_kv.entity.key,), frozenset()
                                )

                ssi_u_includes_combined = any(
                    s > 0 for s, _, _, _, _ in _cross_ent_combined_terms
                )
                ssi_u_includes_interest = bool(
                    (_active_ssi_u_sources & _int_leaf_set)
                    or any(s > 0 for s, _, _, _, _ in _cross_ent_int_terms)
                    or ssi_u_includes_combined
                )
                ssi_u_includes_dividend = bool(
                    (_active_ssi_u_sources & _div_leaf_set)
                    or any(s > 0 for s, _, _, _, _ in _cross_ent_div_terms)
                    or ssi_u_includes_combined
                )
                int_v_h = person.get_holder("medicaid_ltss_interest_income")
                int_v_direct_in = int_v_h is not None and target_period in (
                    set(int_v_h.get_input_periods(branch_name=branch_name))
                    & set(int_v_h.get_known_periods(branch_name=branch_name))
                )
                int_mk_h = (
                    person.get_holder(
                        "medicaid_ltss_interest_income_sparse_explicit_marker"
                    )
                    if "medicaid_ltss_interest_income_sparse_explicit_marker"
                    in sim_chk.tax_benefit_system.variables
                    else None
                )
                if int_mk_h is not None and target_period in set(
                    int_mk_h.get_input_periods(branch_name=branch_name)
                ):
                    int_v_direct_row = np.asarray(
                        person(
                            "medicaid_ltss_interest_income_sparse_explicit_marker",
                            target_period,
                        ),
                        dtype=bool,
                    )
                elif int_v_direct_in:
                    int_v_direct_row = np.ones(person.count, dtype=bool)
                div_v_h = person.get_holder("medicaid_ltss_dividend_income")
                div_v_direct_in = div_v_h is not None and target_period in (
                    set(div_v_h.get_input_periods(branch_name=branch_name))
                    & set(div_v_h.get_known_periods(branch_name=branch_name))
                )
                div_mk_h = (
                    person.get_holder(
                        "medicaid_ltss_dividend_income_sparse_explicit_marker"
                    )
                    if "medicaid_ltss_dividend_income_sparse_explicit_marker"
                    in sim_chk.tax_benefit_system.variables
                    else None
                )
                if div_mk_h is not None and target_period in set(
                    div_mk_h.get_input_periods(branch_name=branch_name)
                ):
                    div_v_direct_row = np.asarray(
                        person(
                            "medicaid_ltss_dividend_income_sparse_explicit_marker",
                            target_period,
                        ),
                        dtype=bool,
                    )
                elif div_v_direct_in:
                    div_v_direct_row = np.ones(person.count, dtype=bool)
            rep_int_t = np.asarray(
                person("medicaid_ltss_reported_interest_income", target_period),
                dtype=np.float32,
            )
            rep_div_t = np.asarray(
                person("medicaid_ltss_reported_dividend_income", target_period),
                dtype=np.float32,
            )
            qit_u_direct_row = qit_u_row_direct
            pa_va_use_annual_u = (
                ssi_int_div_state
                & (~has_direct_u)
                & (not gu_reformed)
                & (~qit_u_direct_row)
                & (not ssi_u_direct_in)
                & ((not ssi_u_reformed) | _ssi_u_declarative_only)
                & (~int_v_direct_row)
                & (~div_v_direct_row)
                & (np.asarray(rep_u_val, dtype=np.float32) == -1)
                & (rep_int_t == -1)
                & (rep_div_t == -1)
                & (
                    np.asarray(qit_u, dtype=np.float32)
                    == np.asarray(
                        person("medicaid_ltss_gross_unearned_income", target_period),
                        dtype=np.float32,
                    )
                )
            )
            countable_excl_res_int_div = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_countable_interest_and_dividend_income",
                        target_period,
                    ),
                    0,
                )
            )

            def _is_ann_var_reformed(v_name, yr_p):
                if sim_chk is None:
                    return False
                try:
                    _ab_v = parameters(yr_p).gov.abolitions
                    if v_name in _ab_v and bool(_ab_v[v_name]):
                        return True
                except Exception:
                    pass
                from policyengine_us.system import system as _ann_base_sys

                _av = sim_chk.tax_benefit_system.variables.get(v_name)
                _abv = _ann_base_sys.variables.get(v_name)
                if _av is None or _abv is None:
                    return True
                _afn = _av.get_formula(yr_p)
                _abfn = _abv.get_formula(yr_p)
                return (
                    getattr(_av, "is_neutralized", False)
                    or getattr(_av, "is_deleted", False)
                    or getattr(_av, "adds", None) != getattr(_abv, "adds", None)
                    or getattr(_av, "subtracts", None)
                    != getattr(_abv, "subtracts", None)
                    or getattr(_av, "defined_for", None)
                    != getattr(_abv, "defined_for", None)
                    or (
                        _afn is not _abfn
                        and (
                            _afn is None
                            or _abfn is None
                            or getattr(_afn, "__code__", None)
                            != getattr(_abfn, "__code__", None)
                        )
                    )
                )

            def _eval_int_leaf64(leaf_name, yr_p):
                if leaf_name == "interest_income":
                    int_h = (
                        person.get_holder("interest_income")
                        if sim_chk is not None
                        else None
                    )
                    int_direct = int_h is not None and yr_p in int_h.get_input_periods(
                        branch_name=branch_name
                    )
                    if int_direct or _is_ann_var_reformed("interest_income", yr_p):
                        return _recover_cents(max_(person("interest_income", yr_p), 0))
                    return _recover_cents(
                        max_(person("taxable_interest_income", yr_p), 0)
                    ) + _recover_cents(
                        max_(person("tax_exempt_interest_income", yr_p), 0)
                    )
                return _recover_cents(max_(person(leaf_name, yr_p), 0))

            def _eval_div_leaf64(leaf_name, yr_p):
                if leaf_name == "dividend_income":
                    div_h = (
                        person.get_holder("dividend_income")
                        if sim_chk is not None
                        else None
                    )
                    div_direct = div_h is not None and yr_p in div_h.get_input_periods(
                        branch_name=branch_name
                    )
                    if div_direct or _is_ann_var_reformed("dividend_income", yr_p):
                        return _recover_cents(max_(person("dividend_income", yr_p), 0))
                    return _eval_div_leaf64("ordinary_dividend_income", yr_p)
                if leaf_name == "ordinary_dividend_income":
                    ord_h = (
                        person.get_holder("ordinary_dividend_income")
                        if sim_chk is not None
                        else None
                    )
                    ord_direct = ord_h is not None and yr_p in ord_h.get_input_periods(
                        branch_name=branch_name
                    )
                    if ord_direct or _is_ann_var_reformed(
                        "ordinary_dividend_income", yr_p
                    ):
                        return _recover_cents(
                            max_(person("ordinary_dividend_income", yr_p), 0)
                        )
                    return _recover_cents(
                        max_(person("qualified_dividend_income", yr_p), 0)
                    ) + _recover_cents(
                        max_(person("non_qualified_dividend_income", yr_p), 0)
                    )
                return _recover_cents(max_(person(leaf_name, yr_p), 0))

            def _eval_annual_decl_at64(v_nm, yr_p, _seen_a=frozenset()):
                _av_obj = (
                    sim_chk.tax_benefit_system.variables.get(v_nm)
                    if sim_chk is not None
                    else None
                )
                if _av_obj is None:
                    return _recover_cents(person(v_nm, yr_p))
                _av_ent = _av_obj.entity.key
                _av_pop = (
                    person if _av_ent == "person" else sim_chk.populations[_av_ent]
                )
                _av_ab = False
                try:
                    _ab_a = parameters(yr_p).gov.abolitions
                    _av_ab = v_nm in _ab_a and bool(_ab_a[v_nm])
                except Exception:
                    pass
                _av_end = getattr(_av_obj, "end", None)
                if (
                    _av_ab
                    or getattr(_av_obj, "is_neutralized", False)
                    or getattr(_av_obj, "is_deleted", False)
                    or (_av_end is not None and str(_av_end) < str(yr_p.start))
                ):
                    return _recover_cents(_av_pop(v_nm, yr_p))
                _av_h = (
                    sim_chk.get_holder(v_nm)
                    if sim_chk is not None
                    else person.get_holder(v_nm)
                )
                _av_in = (
                    set(_av_h.get_input_periods(branch_name=branch_name))
                    & set(_av_h.get_known_periods(branch_name=branch_name))
                    if _av_h is not None
                    else set()
                )
                if (
                    v_nm in _seen_a
                    or any(yr_p.contains(_ip) or _ip.contains(yr_p) for _ip in _av_in)
                    or getattr(_av_obj, "definition_period", None) == MONTH
                    or _av_obj.get_formula(yr_p) is not None
                    or getattr(_av_obj, "defined_for", None) is not None
                    or (
                        getattr(_av_obj, "adds", None) is None
                        and getattr(_av_obj, "subtracts", None) is None
                    )
                ):
                    return _recover_cents(_av_pop(v_nm, yr_p))
                _next_sa = _seen_a | {v_nm}
                _atot = np.zeros(_av_pop.count, dtype=np.float64)
                for _sgn_a, _spec_a in (
                    (1.0, getattr(_av_obj, "adds", None)),
                    (-1.0, getattr(_av_obj, "subtracts", None)),
                ):
                    for _ch in _expand_decl_spec(_spec_a, yr_p):
                        if _ch in sim_chk.tax_benefit_system.variables:
                            _ch_v = sim_chk.tax_benefit_system.variables[_ch]
                            _ch_ent = _ch_v.entity.key
                            if getattr(_ch_v, "definition_period", None) == MONTH:
                                _ch_pop = (
                                    person
                                    if _ch_ent == "person"
                                    else sim_chk.populations[_ch_ent]
                                )
                                _ch_ab = False
                                try:
                                    _ab_ch = parameters(yr_p).gov.abolitions
                                    _ch_ab = _ch in _ab_ch and bool(_ab_ch[_ch])
                                except Exception:
                                    pass
                                _ch_end = getattr(_ch_v, "end", None)
                                _ch_is_decl = bool(
                                    getattr(_ch_v, "adds", None)
                                    or getattr(_ch_v, "subtracts", None)
                                )
                                if (
                                    _ch_ab
                                    or getattr(_ch_v, "is_neutralized", False)
                                    or getattr(_ch_v, "is_deleted", False)
                                    or (
                                        (not _ch_is_decl)
                                        and _ch_end is not None
                                        and str(_ch_end) < str(yr_p.start)
                                    )
                                ):
                                    _ch_val = np.full(
                                        _ch_pop.count,
                                        float(
                                            getattr(_ch_v, "default_value", 0.0) or 0.0
                                        ),
                                        dtype=np.float64,
                                    )
                                else:
                                    _ch_val = np.zeros(_ch_pop.count, dtype=np.float64)
                                    if (
                                        getattr(_ch_v, "quantity_type", None)
                                        == QuantityType.STOCK
                                    ):
                                        _ch_val = _eval_monthly_decl_at64(
                                            _ch,
                                            yr_p.get_subperiods(MONTH)[-1],
                                            _next_sa,
                                        )
                                    else:
                                        for _mp_a in yr_p.get_subperiods(MONTH):
                                            _ch_val = _ch_val + _eval_monthly_decl_at64(
                                                _ch, _mp_a, _next_sa
                                            )
                            else:
                                _ch_val = _eval_annual_decl_at64(_ch, yr_p, _next_sa)
                            if _ch_ent != _av_ent:
                                _ch_val = np.asarray(
                                    sim_chk.map_result(_ch_val, _ch_ent, _av_ent),
                                    dtype=np.float64,
                                )
                            _atot = _atot + _sgn_a * _ch_val
                        else:
                            _atot = _atot + _sgn_a * float(
                                sim_chk.tax_benefit_system.parameters.get_child(_ch)(
                                    yr_p
                                )
                            )
                return _atot

            def _eval_monthly_decl_at64(v_nm, mp, _seen_m=frozenset()):
                _mv_obj = (
                    sim_chk.tax_benefit_system.variables.get(v_nm)
                    if sim_chk is not None
                    else None
                )
                if _mv_obj is None:
                    return _recover_cents(person(v_nm, mp))
                _mv_ent = _mv_obj.entity.key
                _mv_pop = (
                    person if _mv_ent == "person" else sim_chk.populations[_mv_ent]
                )
                _mv_ab = False
                try:
                    _ab_m = parameters(mp).gov.abolitions
                    _mv_ab = v_nm in _ab_m and bool(_ab_m[v_nm])
                except Exception:
                    pass
                if (
                    _mv_ab
                    or getattr(_mv_obj, "is_neutralized", False)
                    or getattr(_mv_obj, "is_deleted", False)
                ):
                    return np.full(
                        _mv_pop.count,
                        float(getattr(_mv_obj, "default_value", 0.0) or 0.0),
                        dtype=np.float64,
                    )
                _mv_h = (
                    sim_chk.get_holder(v_nm)
                    if sim_chk is not None
                    else person.get_holder(v_nm)
                )
                _mv_in = (
                    set(_mv_h.get_input_periods(branch_name=branch_name))
                    & set(_mv_h.get_known_periods(branch_name=branch_name))
                    if _mv_h is not None
                    else set()
                )
                if (
                    v_nm in _seen_m
                    or any(_ip.contains(mp) for _ip in _mv_in)
                    or getattr(_mv_obj, "definition_period", None) != MONTH
                    or _mv_obj.get_formula(mp) is not None
                    or getattr(_mv_obj, "defined_for", None) is not None
                    or (
                        getattr(_mv_obj, "adds", None) is None
                        and getattr(_mv_obj, "subtracts", None) is None
                    )
                ):
                    return _recover_cents(_mv_pop(v_nm, mp))
                _next_sm = _seen_m | {v_nm}
                _mtot = np.zeros(_mv_pop.count, dtype=np.float64)
                for _sgn_m, _spec_m in (
                    (1.0, getattr(_mv_obj, "adds", None)),
                    (-1.0, getattr(_mv_obj, "subtracts", None)),
                ):
                    for _ch in _expand_decl_spec(_spec_m, mp):
                        if _ch in sim_chk.tax_benefit_system.variables:
                            _ch_v = sim_chk.tax_benefit_system.variables[_ch]
                            _ch_ent = _ch_v.entity.key
                            if getattr(_ch_v, "definition_period", None) == MONTH:
                                _ch_val = _eval_monthly_decl_at64(_ch, mp, _next_sm)
                            else:
                                _ch_val = _eval_annual_decl_at64(
                                    _ch, mp.this_year, _next_sm
                                )
                                if (
                                    getattr(_ch_v, "quantity_type", None)
                                    != QuantityType.STOCK
                                ):
                                    _ch_val = _ch_val / float(MONTHS_IN_YEAR)
                            if _ch_ent != _mv_ent:
                                _ch_val = np.asarray(
                                    sim_chk.map_result(_ch_val, _ch_ent, _mv_ent),
                                    dtype=np.float64,
                                )
                            _mtot = _mtot + _sgn_m * _ch_val
                        else:
                            _mtot = _mtot + _sgn_m * float(
                                sim_chk.tax_benefit_system.parameters.get_child(_ch)(mp)
                            )
                return _mtot

            def _eval_ce_chain64(
                leaf_name,
                ent_path,
                yr_p,
                eval_person_leaf,
                excl_mos=frozenset(),
                sum_monthly_stock=False,
            ):
                _ce_v = (
                    sim_chk.tax_benefit_system.variables.get(leaf_name)
                    if sim_chk is not None
                    else None
                )
                if not ent_path:
                    return _recover_cents(
                        sim_chk.calculate(leaf_name, yr_p, map_to="person")
                    )
                _cur_ent = _ce_v.entity.key if _ce_v is not None else "person"
                _cur_def_p = getattr(_ce_v, "definition_period", None)
                if _cur_def_p == MONTH:
                    _vp_m = (
                        person
                        if _cur_ent == "person"
                        else sim_chk.populations[_cur_ent]
                    )
                    if (
                        getattr(_ce_v, "quantity_type", None) == QuantityType.STOCK
                        and not sum_monthly_stock
                    ):
                        _mp_last = yr_p.get_subperiods(MONTH)[-1]
                        if _mp_last in excl_mos:
                            _cur_arr = np.zeros(_vp_m.count, dtype=np.float64)
                        else:
                            _cur_arr = _eval_monthly_decl_at64(leaf_name, _mp_last)
                    else:
                        _cur_arr = np.zeros(_vp_m.count, dtype=np.float64)
                        for _mi in range(MONTHS_IN_YEAR):
                            _mp = yr_p.first_month.offset(_mi, "month")
                            if _mp in excl_mos:
                                continue
                            _cur_arr = _cur_arr + _eval_monthly_decl_at64(
                                leaf_name, _mp
                            )
                else:
                    if _cur_ent == "person":
                        _cur_arr = eval_person_leaf(leaf_name, yr_p)
                    else:
                        _cur_arr = _eval_annual_decl_at64(leaf_name, yr_p)
                    if excl_mos:
                        if getattr(_ce_v, "quantity_type", None) == QuantityType.STOCK:
                            if len(excl_mos) >= MONTHS_IN_YEAR:
                                _cur_arr = np.zeros_like(_cur_arr, dtype=np.float64)
                        else:
                            _keep_frac = max(MONTHS_IN_YEAR - len(excl_mos), 0) / float(
                                MONTHS_IN_YEAR
                            )
                            _cur_arr = _cur_arr * _keep_frac
                for _tgt_ent in reversed(ent_path):
                    if _tgt_ent == _cur_ent:
                        continue
                    _cur_arr = np.asarray(
                        sim_chk.map_result(_cur_arr, _cur_ent, _tgt_ent),
                        dtype=np.float64,
                    )
                    _cur_ent = _tgt_ent
                if _cur_ent != "person":
                    _cur_arr = np.asarray(
                        sim_chk.map_result(_cur_arr, _cur_ent, "person"),
                        dtype=np.float64,
                    )
                return _cur_arr

            def _active_annual_int_signed64(yr_p):
                c_int = _net_ssi_u.get("interest_income", 0)
                c_tax = _net_ssi_u.get("taxable_interest_income", 0)
                c_ex = _net_ssi_u.get("tax_exempt_interest_income", 0)
                if c_int == 0 and c_tax == 0 and c_ex == 0 and not _cross_ent_int_terms:
                    return np.zeros(person.count, dtype=np.float64)
                tot_i = np.zeros(person.count, dtype=np.float64)
                if c_int != 0:
                    tot_i = tot_i + float(c_int) * _eval_int_leaf64(
                        "interest_income", yr_p
                    )
                if c_tax != 0:
                    tot_i = tot_i + float(c_tax) * _eval_int_leaf64(
                        "taxable_interest_income", yr_p
                    )
                if c_ex != 0:
                    tot_i = tot_i + float(c_ex) * _eval_int_leaf64(
                        "tax_exempt_interest_income", yr_p
                    )
                for (
                    _ce_s,
                    _ce_leaf,
                    _ce_path,
                    _ce_excl,
                    _ce_sum_st,
                ) in _cross_ent_int_terms:
                    tot_i = tot_i + float(_ce_s) * _eval_ce_chain64(
                        _ce_leaf,
                        _ce_path,
                        yr_p,
                        _eval_int_leaf64,
                        _ce_excl,
                        sum_monthly_stock=_ce_sum_st,
                    )
                return tot_i

            def _active_annual_div_signed64(yr_p):
                c_div = _net_ssi_u.get("dividend_income", 0)
                c_ord = _net_ssi_u.get("ordinary_dividend_income", 0)
                c_qual = _net_ssi_u.get("qualified_dividend_income", 0)
                c_nonq = _net_ssi_u.get("non_qualified_dividend_income", 0)
                if (
                    c_div == 0
                    and c_ord == 0
                    and c_qual == 0
                    and c_nonq == 0
                    and not _cross_ent_div_terms
                ):
                    return np.zeros(person.count, dtype=np.float64)
                tot_d = np.zeros(person.count, dtype=np.float64)
                if c_div != 0:
                    tot_d = tot_d + float(c_div) * _eval_div_leaf64(
                        "dividend_income", yr_p
                    )
                if c_ord != 0:
                    tot_d = tot_d + float(c_ord) * _eval_div_leaf64(
                        "ordinary_dividend_income", yr_p
                    )
                if c_qual != 0:
                    tot_d = tot_d + float(c_qual) * _eval_div_leaf64(
                        "qualified_dividend_income", yr_p
                    )
                if c_nonq != 0:
                    tot_d = tot_d + float(c_nonq) * _eval_div_leaf64(
                        "non_qualified_dividend_income", yr_p
                    )
                for (
                    _ce_s,
                    _ce_leaf,
                    _ce_path,
                    _ce_excl,
                    _ce_sum_st,
                ) in _cross_ent_div_terms:
                    tot_d = tot_d + float(_ce_s) * _eval_ce_chain64(
                        _ce_leaf,
                        _ce_path,
                        yr_p,
                        _eval_div_leaf64,
                        _ce_excl,
                        sum_monthly_stock=_ce_sum_st,
                    )
                return tot_d

            def _active_annual_combined_signed64(yr_p):
                if not _cross_ent_combined_terms:
                    return np.zeros(person.count, dtype=np.float64)
                tot_c = np.zeros(person.count, dtype=np.float64)
                for (
                    _ce_s,
                    _ce_leaf,
                    _ce_path,
                    _ce_excl,
                    _ce_sum_st,
                ) in _cross_ent_combined_terms:
                    tot_c = tot_c + float(_ce_s) * _eval_ce_chain64(
                        _ce_leaf,
                        _ce_path,
                        yr_p,
                        _eval_int_leaf64,
                        _ce_excl,
                        sum_monthly_stock=_ce_sum_st,
                    )
                return tot_c

            def _active_annual_int64(yr_p):
                if not ssi_u_includes_interest:
                    return np.zeros(person.count, dtype=np.float64)
                return np.maximum(_active_annual_int_signed64(yr_p), 0.0)

            def _active_annual_div64(yr_p):
                if not ssi_u_includes_dividend:
                    return np.zeros(person.count, dtype=np.float64)
                return np.maximum(_active_annual_div_signed64(yr_p), 0.0)

            def _active_annual_int_div64(yr_p):
                if (
                    not ssi_u_includes_interest
                    and not ssi_u_includes_dividend
                    and not ssi_u_includes_combined
                ):
                    return np.zeros(person.count, dtype=np.float64)
                return np.maximum(
                    _active_annual_int_signed64(yr_p)
                    + _active_annual_div_signed64(yr_p)
                    + _active_annual_combined_signed64(yr_p),
                    0.0,
                )

            yr_t = target_period.this_year
            if np.any(pa_va_use_annual_u):
                if ssi_u_reformed and _ssi_u_declarative_only:
                    _tbs_v = (
                        sim_chk.tax_benefit_system.variables
                        if sim_chk is not None
                        else {}
                    )

                    def _decl_src_val64(src_name, target_ent="person", _seen=None):
                        _tgt_pop = (
                            sim_chk.populations[target_ent]
                            if sim_chk is not None
                            else person
                        )
                        if src_name in _tbs_v:
                            _sv = _tbs_v[src_name]
                            _sv_ent = _sv.entity.key
                            _sv_pop = (
                                sim_chk.populations[_sv_ent]
                                if sim_chk is not None
                                else person
                            )
                            _sv_ab = False
                            try:
                                _ab_p = parameters(yr_t).gov.abolitions
                                _sv_ab = src_name in _ab_p and bool(_ab_p[src_name])
                            except Exception:
                                pass
                            if (
                                _sv_ab
                                or getattr(_sv, "is_neutralized", False)
                                or getattr(_sv, "is_deleted", False)
                            ):
                                _def_val_sv = _recover_cents(_sv_pop(src_name, yr_t))
                                if _sv_ent != target_ent and sim_chk is not None:
                                    return np.asarray(
                                        sim_chk.map_result(
                                            _def_val_sv, _sv_ent, target_ent
                                        ),
                                        dtype=np.float64,
                                    )
                                return _def_val_sv
                            # Recursively reconstruct declarative aggregate
                            # variables (baseline or custom multi-hop aliases,
                            # across person or group entities) in float64
                            # before mapping to target_ent so gross income and
                            # exclusions match to the last float64 bit.
                            _seen_s = set() if _seen is None else _seen
                            _val_at_sv = None
                            if src_name not in _seen_s:
                                _sh = (
                                    sim_chk.get_holder(src_name)
                                    if sim_chk is not None
                                    else person.get_holder(src_name)
                                )
                                _sh_in = (
                                    set(_sh.get_input_periods(branch_name=branch_name))
                                    & set(
                                        _sh.get_known_periods(branch_name=branch_name)
                                    )
                                    if _sh is not None
                                    else set()
                                )
                                _sd = any(
                                    yr_t.contains(_ip) or _ip.contains(yr_t)
                                    for _ip in _sh_in
                                )
                                _sv_adds = getattr(_sv, "adds", None)
                                _sv_subs = getattr(_sv, "subtracts", None)
                                _sv_is_mo = (
                                    getattr(_sv, "definition_period", None) == MONTH
                                )
                                if (
                                    _sv_is_mo
                                    and getattr(_sv, "defined_for", None) is None
                                    and (_sv_adds is not None or _sv_subs is not None)
                                ):
                                    _next_seen = _seen_s | {src_name}
                                    _tot = np.zeros(_sv_pop.count, dtype=np.float64)
                                    _ch_yr_cache = {}
                                    _sv_months = (
                                        [yr_t.get_subperiods(MONTH)[-1]]
                                        if getattr(_sv, "quantity_type", None)
                                        == QuantityType.STOCK
                                        else yr_t.get_subperiods(MONTH)
                                    )
                                    for _m_it in _sv_months:
                                        _m_ab = False
                                        try:
                                            _ab_mi = parameters(_m_it).gov.abolitions
                                            _m_ab = src_name in _ab_mi and bool(
                                                _ab_mi[src_name]
                                            )
                                        except Exception:
                                            pass
                                        if _m_ab:
                                            _tot = _tot + float(
                                                getattr(_sv, "default_value", 0.0)
                                                or 0.0
                                            )
                                            continue
                                        if (_sv.get_formula(_m_it) is not None) or any(
                                            _ip.contains(_m_it) for _ip in _sh_in
                                        ):
                                            _tot = _tot + _recover_cents(
                                                _sv_pop(src_name, _m_it)
                                            )
                                            continue
                                        for _sgn_m, _spec_m in (
                                            (1.0, _sv_adds),
                                            (-1.0, _sv_subs),
                                        ):
                                            for _ch in _expand_decl_spec(
                                                _spec_m, _m_it
                                            ):
                                                if _ch in _tbs_v:
                                                    _ch_v = _tbs_v[_ch]
                                                    if (
                                                        getattr(
                                                            _ch_v,
                                                            "definition_period",
                                                            None,
                                                        )
                                                        == MONTH
                                                    ):
                                                        _ch_ent = _ch_v.entity.key
                                                        _mv = _eval_monthly_decl_at64(
                                                            _ch, _m_it
                                                        )
                                                        if (
                                                            _ch_ent != _sv_ent
                                                            and sim_chk is not None
                                                        ):
                                                            _mv = np.asarray(
                                                                sim_chk.map_result(
                                                                    _mv,
                                                                    _ch_ent,
                                                                    _sv_ent,
                                                                ),
                                                                dtype=np.float64,
                                                            )
                                                        _tot = _tot + _sgn_m * _mv
                                                    else:
                                                        if _ch not in _ch_yr_cache:
                                                            _ch_yr_cache[_ch] = (
                                                                _decl_src_val64(
                                                                    _ch,
                                                                    _sv_ent,
                                                                    _next_seen,
                                                                )
                                                            )
                                                        _ch_step = (
                                                            _ch_yr_cache[_ch]
                                                            if getattr(
                                                                _ch_v,
                                                                "quantity_type",
                                                                None,
                                                            )
                                                            == QuantityType.STOCK
                                                            else _ch_yr_cache[_ch]
                                                            / float(MONTHS_IN_YEAR)
                                                        )
                                                        _tot = _tot + _sgn_m * _ch_step
                                                else:
                                                    try:
                                                        _pn_m = parameters(_m_it)
                                                        for _pt in str(_ch).split("."):
                                                            _pn_m = getattr(_pn_m, _pt)
                                                        _tot = _tot + _sgn_m * float(
                                                            _pn_m
                                                        )
                                                    except Exception:
                                                        pass
                                    _val_at_sv = _tot
                                elif (
                                    not _sd
                                    and _sv.get_formula(yr_t) is None
                                    and getattr(_sv, "defined_for", None) is None
                                    and (_sv_adds is not None or _sv_subs is not None)
                                ):
                                    _next_seen = _seen_s | {src_name}
                                    _tot = np.zeros(_sv_pop.count, dtype=np.float64)
                                    for _ch in _expand_decl_spec(_sv_adds, yr_t):
                                        _tot = _tot + _decl_src_val64(
                                            _ch, _sv_ent, _next_seen
                                        )
                                    for _ch in _expand_decl_spec(_sv_subs, yr_t):
                                        _tot = _tot - _decl_src_val64(
                                            _ch, _sv_ent, _next_seen
                                        )
                                    _val_at_sv = _tot
                            if _val_at_sv is None:
                                _val_at_sv = _recover_cents(_sv_pop(src_name, yr_t))
                            if _sv_ent != target_ent and sim_chk is not None:
                                return np.asarray(
                                    sim_chk.map_result(_val_at_sv, _sv_ent, target_ent),
                                    dtype=np.float64,
                                )
                            return _val_at_sv
                        try:
                            _pn = parameters(yr_t)
                            for _pt in str(src_name).split("."):
                                _pn = getattr(_pn, _pt)
                            return np.full(_tgt_pop.count, float(_pn), dtype=np.float64)
                        except Exception:
                            return np.zeros(_tgt_pop.count, dtype=np.float64)

                    pa_ann_tot64 = np.zeros(person.count, dtype=np.float64)
                    for _src in _expanded_ssi_u_adds:
                        pa_ann_tot64 = pa_ann_tot64 + _decl_src_val64(_src)
                    for _sub in _expanded_ssi_u_subs:
                        pa_ann_tot64 = pa_ann_tot64 - _decl_src_val64(_sub)
                    pa_ann_tot64 = np.maximum(pa_ann_tot64, 0.0)
                else:
                    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_gross_unearned_income import (
                        _annual_unearned_total64,
                    )

                    pa_ann_tot64 = _annual_unearned_total64(
                        person, yr_t, parameters, rep_u_val
                    )
                ann_int_div_excludable = np.maximum(
                    _active_annual_int_div64(yr_t)
                    - countable_excl_res_int_div * float(MONTHS_IN_YEAR),
                    0.0,
                )
                pa_exact_unearned_after_int_div = np.maximum(
                    (pa_ann_tot64 - ann_int_div_excludable) / float(MONTHS_IN_YEAR),
                    0.0,
                )
            else:
                pa_exact_unearned_after_int_div = mn_unearned_gross
            # Whenever annual interest/dividends come through ssi_unearned_income
            # (no explicit monthly gross or interest/dividend input for this row),
            # deduct ONLY the exact interest/dividend sources active in
            # ssi_unearned_income (honoring partial adds, alternate adds paths,
            # and reformed interest_income / dividend_income aggregates).
            _gu_row_direct = _sparse_row_mask(
                "medicaid_ltss_gross_unearned_income", gu_direct_in
            )
            _qit_u_is_reformed = not _is_unmodified_baseline(
                "medicaid_ltss_qit_adjusted_unearned_income", target_period
            )
            if _qit_u_is_reformed:
                _gu_cmp_qit = np.maximum(
                    np.asarray(
                        person("medicaid_ltss_gross_unearned_income", target_period),
                        dtype=np.float64,
                    ),
                    0.0,
                )
                _qit_u_reformed_mod = (
                    np.abs(np.asarray(qit_u, dtype=np.float64) - _gu_cmp_qit) > 0.005
                )
            else:
                _qit_u_reformed_mod = np.zeros(person.count, dtype=bool)
            ssi_u_gross_is_annual = (
                (~has_direct_u)
                & (not gu_reformed)
                & (qit_u_unmod | (~_qit_u_reformed_mod))
                & (~qit_u_direct_row)
                & (not ssi_u_direct_in)
                & (np.asarray(rep_u_val, dtype=np.float32) == -1)
            )
            ssi_u_uses_annual_int_src = (
                ssi_u_gross_is_annual & (rep_int_t == -1) & (~int_v_direct_row)
            )
            ssi_u_uses_annual_div_src = (
                ssi_u_gross_is_annual & (rep_div_t == -1) & (~div_v_direct_row)
            )
            _qit_u_itself_ov = qit_u_direct_row | _qit_u_reformed_mod
            _int_explicit_monthly = (rep_int_t != -1) | int_v_direct_row
            _div_explicit_monthly = (rep_div_t != -1) | div_v_direct_row
            _allow_int_fallback = _int_explicit_monthly | (
                (~_qit_u_itself_ov) & (~(use_ov_u | _gu_row_direct))
            )
            _allow_div_fallback = _div_explicit_monthly | (
                (~_qit_u_itself_ov) & (~(use_ov_u | _gu_row_direct))
            )
            mn_ssi_int_raw = np.where(
                ssi_u_uses_annual_int_src,
                _active_annual_int64(yr_t) / float(MONTHS_IN_YEAR),
                np.where(
                    _allow_int_fallback,
                    _recover_cents(
                        max_(person("medicaid_ltss_interest_income", target_period), 0)
                    ),
                    0.0,
                ),
            )
            mn_ssi_div_raw = np.where(
                ssi_u_uses_annual_div_src,
                _active_annual_div64(yr_t) / float(MONTHS_IN_YEAR),
                np.where(
                    _allow_div_fallback,
                    _recover_cents(
                        max_(person("medicaid_ltss_dividend_income", target_period), 0)
                    ),
                    0.0,
                ),
            )
            _ann_int_mo = _active_annual_int_signed64(yr_t) / float(MONTHS_IN_YEAR)
            _ann_div_mo = _active_annual_div_signed64(yr_t) / float(MONTHS_IN_YEAR)
            _ann_comb_mo = _active_annual_combined_signed64(yr_t) / float(
                MONTHS_IN_YEAR
            )
            _signed_int_cap = np.where(
                _ann_int_mo < 0.0, _ann_int_mo, np.minimum(mn_ssi_int_raw, _ann_int_mo)
            )
            _signed_div_cap = np.where(
                _ann_div_mo < 0.0, _ann_div_mo, np.minimum(mn_ssi_div_raw, _ann_div_mo)
            )
            mn_ssi_int_div_mixed = np.where(
                ssi_u_uses_annual_int_src & (~ssi_u_uses_annual_div_src),
                np.maximum(
                    _ann_int_mo
                    + np.where(
                        (_ann_comb_mo != 0.0) | (_ann_div_mo < 0.0),
                        _ann_comb_mo + _signed_div_cap,
                        _ann_comb_mo + mn_ssi_div_raw,
                    ),
                    0.0,
                ),
                np.where(
                    (~ssi_u_uses_annual_int_src) & ssi_u_uses_annual_div_src,
                    np.maximum(
                        _ann_div_mo
                        + np.where(
                            (_ann_comb_mo != 0.0) | (_ann_int_mo < 0.0),
                            _ann_comb_mo + _signed_int_cap,
                            _ann_comb_mo + mn_ssi_int_raw,
                        ),
                        0.0,
                    ),
                    np.where(
                        ssi_u_gross_is_annual
                        & (
                            (_ann_comb_mo != 0.0)
                            | (_ann_int_mo < 0.0)
                            | (_ann_div_mo < 0.0)
                        ),
                        np.maximum(
                            _ann_comb_mo + _signed_int_cap + _signed_div_cap,
                            0.0,
                        ),
                        np.maximum(mn_ssi_int_raw + mn_ssi_div_raw, 0.0),
                    ),
                ),
            )
            mn_ssi_int_div_raw = np.where(
                ssi_u_uses_annual_int_src & ssi_u_uses_annual_div_src,
                _active_annual_int_div64(yr_t) / float(MONTHS_IN_YEAR),
                mn_ssi_int_div_mixed,
            )
            mn_pa_int_div = np.where(
                ssi_int_div_state & (~pa_va_use_annual_u),
                np.maximum(mn_ssi_int_div_raw - countable_excl_res_int_div, 0.0),
                0.0,
            )
            mn_unearned_after_pa_int_div = np.where(
                pa_va_use_annual_u,
                pa_exact_unearned_after_int_div,
                np.maximum(mn_unearned_gross - mn_pa_int_div, 0.0),
            )
            mn_unearned_base = np.maximum(
                mn_unearned_after_pa_int_div - mn_va_aa - mn_fed_non_inc, 0.0
            )
            mn_state_local_nb = np.minimum(
                _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_state_local_needs_based_assistance",
                            target_period,
                        ),
                        0,
                    )
                ),
                mn_unearned_base,
            )
            # VA (DMAS M1460.611) and PA (approved State Plan Attachment 2.6-A
            # p. 44; 42 CFR § 435.831(b)(2); 20 CFR § 416.1124(c)(2)) both use
            # SSI methodology for ABD medically needy and therefore exclude
            # wholly state/local needs-based assistance from countable unearned
            # income (and remove it from the $20 general disregard bar).
            mn_unearned = np.where(
                (st_t == st_vals.VA) | (st_t == st_vals.PA),
                np.maximum(mn_unearned_base - mn_state_local_nb, 0.0),
                mn_unearned_base,
            )
            mn_needs_based_raw = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_qit_adjusted_needs_based_income", target_period
                    ),
                    0,
                )
            )
            mn_needs_based_bar = np.where(
                (st_t == st_vals.VA) | (st_t == st_vals.PA),
                np.maximum(mn_needs_based_raw - mn_state_local_nb, 0.0),
                mn_needs_based_raw,
            )
            mn_unearned_disregard = np.minimum(
                np.maximum(mn_unearned - mn_needs_based_bar, 0.0),
                float(ssi_ex.general),
            )
            mn_unused_general = np.maximum(
                float(ssi_ex.general) - mn_unearned_disregard, 0.0
            )
            # Virginia (DMAS M1460.611) and Pennsylvania (42 CFR § 435.831(b)(2),
            # approved PA State Plan Attachment 2.6-A p. 44) both use SSI income
            # methodology for ABD medically needy and therefore apply the SSI
            # student earned-income exclusion (20 CFR § 416.1112(c)(3),
            # § 416.1861, SSA POMS SI 00820.510) consecutively ONLY across
            # qualifying regular-attendance eligibility months in the calendar
            # year up to the annual cap ($9,730 in 2026) before the $20 general
            # and $65 + IRWE + 1/2 earned disregards.
            mn_student_excl = np.zeros_like(mn_earned, dtype=np.float64)
            stu_state_mask = (st_t == st_vals.VA) | (st_t == st_vals.PA)
            if np.any(stu_state_mask):
                stu_p = ssi_ex.blind_or_disabled_working_student
                tp_yr = target_period.this_year
                reg_att_cur = np.asarray(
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
                set_cur = ltss_setting_at(person, target_period)
                in_elig_cur = set_cur == set_cur.possible_values.INSTITUTIONAL
                if in_budget_mask is not None and (
                    budget_start_period is None
                    or target_period.start >= budget_start_period.start
                ):
                    in_elig_cur = in_elig_cur | in_budget_mask
                cur_stu_age = _ssa_month_age(
                    target_period, through_attainment_month=True
                )
                cur_va_age = _ssa_month_age(target_period, day_before_rule=False)
                # Under 20 CFR § 416.1861(a)(2) and VA DMAS M05 p. 60, ordinary
                # school attendance for the federal SSI student earned-income
                # exclusion starts in grade 7 (age >= 12); however, approved VA
                # SPA VA-24-0004 § C and DMAS M0310.105 (standard birthday age,
                # not SSI's day-before rule) grant the full earned-income
                # disregard to any medically needy child under 19 who is a
                # student regardless of grade level.
                ft_age_ok_cur = (cur_stu_age >= 12) | (
                    (st_t == st_vals.VA) & (cur_va_age < 19)
                )
                ft_cur = (
                    person("is_full_time_student", tp_yr) & ft_age_ok_cur & in_elig_cur
                )
                va_stu_any = np.asarray(
                    person("is_full_time_student", tp_yr), dtype=bool
                ) | np.asarray(
                    person(
                        "medicaid_ltss_is_ssi_regularly_attending_student",
                        target_period,
                    ),
                    dtype=bool,
                )
                _va_stu_sim = getattr(person, "simulation", None)
                _va_stu_vars = (
                    _va_stu_sim.tax_benefit_system.variables
                    if _va_stu_sim is not None
                    else {}
                )
                # Note: `is_full_time_student` already incorporates `is_in_k12_school`
                # (which imputes True for ages 5-17) while allowing callers to explicitly
                # pass `is_full_time_student=False`, so only OR `is_in_k12_school` when
                # `is_in_k12_school` was explicitly supplied as an input for `tp_yr`.
                if "is_in_k12_school" in _va_stu_vars and _va_stu_sim is not None:
                    _k12_h = person.get_holder("is_in_k12_school")
                    if _k12_h is not None and tp_yr in set(
                        _k12_h.get_input_periods(
                            branch_name=getattr(_va_stu_sim, "branch_name", "default")
                        )
                    ):
                        va_stu_any = va_stu_any | np.asarray(
                            person("is_in_k12_school", tp_yr), dtype=bool
                        )
                for _va_stu_v in (
                    "is_part_time_college_student",
                    "is_full_time_college_student",
                    "four_year_college_student",
                    "technical_institution_student",
                    "is_in_secondary_school",
                    "is_in_k12_nonpublic_school",
                ):
                    if _va_stu_v in _va_stu_vars:
                        va_stu_any = va_stu_any | np.asarray(
                            person(_va_stu_v, tp_yr), dtype=bool
                        )
                va_under19_state_student = (
                    (st_t == st_vals.VA)
                    & (cur_va_age < 19)
                    & in_elig_cur
                    & (va_stu_any | reg_att_cur)
                )
                stu_att_cur = (
                    np.where(reg_exp_cur, reg_att_cur, reg_att_cur | ft_cur)
                    | va_under19_state_student
                )
                is_stu_bd = stu_state_mask & (
                    person("is_blind", tp_yr)
                    | person("meets_ssi_disability_criteria", tp_yr)
                    | person("is_ssi_disabled", tp_yr)
                    | (person("is_ssi_aged_blind_disabled", tp_yr) & (cur_stu_age < 65))
                )
                # Approved SPA VA-24-0004 (ABD medically needy § C, p. 50) &
                # VA DMAS M0310.105: Virginia's state under-19 full earned-income
                # disregard uses calendar birthday attainment and is independent
                # of federal SSI's student age limit (stu_p.age_limit).
                va_under19_full_stu = is_stu_bd & va_under19_state_student
                is_stu_bd_age_cur = is_stu_bd & (cur_stu_age < stu_p.age_limit)
                is_mn_student = (is_stu_bd_age_cur & stu_att_cur) | va_under19_full_stu
                if np.any(is_mn_student):
                    stu_mo = float(stu_p.amount)
                    stu_cap = float(stu_p.cap)
                    used_excl = np.zeros_like(mn_earned, dtype=np.float64)
                    cur_m = target_period.start.month
                    sim_s = getattr(person, "simulation", None)
                    ssi_h_s = (
                        person.get_holder("ssi")
                        if sim_s is not None
                        and "ssi" in sim_s.tax_benefit_system.variables
                        else None
                    )
                    ssi_input_ps = (
                        set(ssi_h_s.get_input_periods(branch_name=branch_name))
                        if ssi_h_s is not None
                        else set()
                    )
                    rec_ssi_h_s = (
                        person.get_holder("receives_ssi")
                        if sim_s is not None
                        and "receives_ssi" in sim_s.tax_benefit_system.variables
                        else None
                    )
                    rec_ssi_input_ps = (
                        set(rec_ssi_h_s.get_input_periods(branch_name=branch_name))
                        if rec_ssi_h_s is not None
                        else set()
                    )
                    prior_elig_h = (
                        person.get_holder(
                            "medicaid_ltss_prior_month_student_exclusion_eligible"
                        )
                        if sim_s is not None
                        and "medicaid_ltss_prior_month_student_exclusion_eligible"
                        in sim_s.tax_benefit_system.variables
                        else None
                    )
                    prior_elig_in_ps = (
                        set(prior_elig_h.get_input_periods(branch_name=branch_name))
                        if prior_elig_h is not None
                        else set()
                    )
                    for prev_m in range(1, cur_m):
                        prev_p = target_period.offset(prev_m - cur_m, "month")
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
                        # Under SSA POMS SI 00820.510, only months in which the
                        # applicant was actually eligible (inside the current
                        # budget period, explicitly flagged as prior-month
                        # student-exclusion eligible, explicitly documented with
                        # prior-month SSI student attendance when prior-month
                        # eligibility was not explicitly set false, or receiving
                        # explicitly reported monthly/annual SSI) consume the
                        # annual $9,730 student cap. Private-pay institutional
                        # residence alone does NOT burn the annual cap.
                        prev_in_elig = np.asarray(
                            person(
                                "medicaid_ltss_prior_month_student_exclusion_eligible",
                                prev_p,
                            ),
                            dtype=bool,
                        )
                        prev_elig_exp = np.asarray(
                            person(
                                "medicaid_ltss_prior_month_student_exclusion_eligible_explicit_marker",
                                prev_p,
                            ),
                            dtype=bool,
                        )
                        prev_in_elig = prev_in_elig | (
                            ~prev_elig_exp & prev_reg_exp & prev_reg
                        )
                        prev_fed_ssi = np.zeros(person.count, dtype=bool)
                        if prev_p in ssi_input_ps:
                            prev_fed_ssi = person("ssi", prev_p) > 0
                        elif prev_p.this_year in ssi_input_ps:
                            prev_fed_ssi = person("ssi", prev_p.this_year) > 0
                        # Batch 8 R51 P2 #3 & #4: Honor dated receives_ssi
                        # formulas AND preserve each row's annual receives_ssi
                        # when an unrelated household supplies a monthly
                        # receives_ssi entry (e.g. January False) that would
                        # otherwise pad/erase another applicant's annual True.
                        from policyengine_us.tools.ltss_mn_inputs import (
                            _is_var_reformed as _b8_is_var_ref,
                        )

                        _rec_ssi_ref_p = sim_s is not None and (
                            _b8_is_var_ref(
                                sim_s.tax_benefit_system,
                                "receives_ssi",
                                period_obj=prev_p,
                            )
                            or _b8_is_var_ref(
                                sim_s.tax_benefit_system,
                                "receives_ssi",
                                period_obj=prev_p.this_year,
                            )
                        )
                        _post_build_touched = False
                        _cur_s = sim_s
                        _seen_s = set()
                        _raw_b_in = None
                        _va_def_p_str = ""
                        while _cur_s is not None and id(_cur_s) not in _seen_s:
                            _seen_s.add(id(_cur_s))
                            _pb_set = getattr(_cur_s, "_ltss_post_build_rec_ssi", None)
                            if _pb_set and (
                                (branch_name, str(prev_p)) in _pb_set
                                or ("default", str(prev_p)) in _pb_set
                                or (branch_name, str(prev_p.this_year)) in _pb_set
                                or ("default", str(prev_p.this_year)) in _pb_set
                            ):
                                _post_build_touched = True
                            if not _va_def_p_str:
                                _va_dp_c = getattr(
                                    _cur_s, "_ltss_builder_default_period", None
                                )
                                if _va_dp_c:
                                    _va_def_p_str = str(_va_dp_c)
                            if _raw_b_in is None:
                                _cand_in = getattr(
                                    _cur_s, "_ltss_builder_input", None
                                ) or getattr(_cur_s, "situation_input", None)
                                if isinstance(_cand_in, dict) and isinstance(
                                    _cand_in.get("people"), dict
                                ):
                                    _raw_b_in = _cand_in
                            _cur_s = getattr(_cur_s, "parent_branch", None) or getattr(
                                _cur_s, "default_branch", None
                            )
                        _axis_rec_ssi_mask = np.zeros(person.count, dtype=bool)
                        _axis_rec_ssi_all = False
                        if isinstance(_raw_b_in, dict) and isinstance(
                            _raw_b_in.get("axes"), (list, tuple)
                        ):
                            import operator as _op_va
                            from policyengine_core import periods as _pe_va_ax

                            _p_str_ax = str(prev_p)
                            _yr_str_ax = str(prev_p.this_year)
                            _raw_p_keys_ax = (
                                list(_raw_b_in["people"].keys())
                                if isinstance(_raw_b_in.get("people"), dict)
                                else []
                            )
                            _n_base_va = len(_raw_p_keys_ax)
                            for _ax_grp in _raw_b_in["axes"]:
                                if not isinstance(_ax_grp, (list, tuple)):
                                    continue
                                for _ax_item in _ax_grp:
                                    if not isinstance(_ax_item, dict):
                                        continue
                                    if _ax_item.get("name") != "receives_ssi":
                                        continue
                                    _ax_p_raw = _ax_item.get("period") or _va_def_p_str
                                    if _ax_p_raw:
                                        try:
                                            _ax_p = str(_pe_va_ax.period(_ax_p_raw))
                                        except Exception:
                                            _ax_p = str(_ax_p_raw)
                                    else:
                                        _ax_p = ""
                                    if _ax_p in ("", _p_str_ax, _yr_str_ax):
                                        if _n_base_va > 0 and (
                                            person.count % _n_base_va == 0
                                        ):
                                            try:
                                                _ax_idx = _op_va.index(
                                                    _ax_item.get("index", 0)
                                                )
                                            except TypeError:
                                                _ax_idx = 0
                                            _axis_rec_ssi_mask[_ax_idx::_n_base_va] = (
                                                True
                                            )
                                        else:
                                            _axis_rec_ssi_all = True
                        if _rec_ssi_ref_p:
                            _rec_ssi_abol_p = False
                            try:
                                _va_ab_node = getattr(
                                    parameters(prev_p).gov, "abolitions", None
                                )
                                if _va_ab_node is not None:
                                    try:
                                        _rec_ssi_abol_p = bool(
                                            _va_ab_node["receives_ssi"]
                                        )
                                    except Exception:
                                        _rec_ssi_abol_p = bool(
                                            getattr(_va_ab_node, "receives_ssi", False)
                                        )
                            except Exception:
                                pass
                            _rec_v_chk = sim_s.tax_benefit_system.variables.get(
                                "receives_ssi"
                            )
                            _rec_ssi_raw = np.asarray(
                                person("receives_ssi", prev_p), dtype=bool
                            )
                            _has_any_rec_in = (
                                prev_p in rec_ssi_input_ps
                                or prev_p.this_year in rec_ssi_input_ps
                            )
                            if _rec_ssi_abol_p or getattr(
                                _rec_v_chk, "is_neutralized", False
                            ):
                                _rec_ssi_raw = np.zeros(person.count, dtype=bool)
                            elif _has_any_rec_in:
                                _rec_dir_m = None
                                if (
                                    not _post_build_touched
                                    and not _axis_rec_ssi_all
                                    and _raw_b_in is not None
                                ):
                                    from policyengine_core import periods as _pe_va_r

                                    _raw_people_r = _raw_b_in["people"]
                                    _raw_keys_r = list(_raw_people_r.keys())
                                    _p_ids_r = list(getattr(person, "ids", ()))
                                    _p_str_r = str(prev_p)
                                    _yr_str_r = str(prev_p.this_year)
                                    _row_m_has = np.zeros(person.count, dtype=bool)
                                    _row_m_val = np.zeros(person.count, dtype=bool)
                                    _row_y_has = np.zeros(person.count, dtype=bool)
                                    _row_y_val = np.zeros(person.count, dtype=bool)
                                    for _idx_rr in range(person.count):
                                        if _axis_rec_ssi_mask[_idx_rr]:
                                            continue
                                        _pid_rr = (
                                            str(_p_ids_r[_idx_rr])
                                            if _idx_rr < len(_p_ids_r)
                                            else None
                                        )
                                        _bkey_rr = (
                                            _pid_rr
                                            if _pid_rr in _raw_people_r
                                            else (
                                                _raw_keys_r[_idx_rr % len(_raw_keys_r)]
                                                if _raw_keys_r
                                                else None
                                            )
                                        )
                                        _pobj_rr = (
                                            _raw_people_r.get(_bkey_rr)
                                            if _bkey_rr is not None
                                            else None
                                        )
                                        if not isinstance(_pobj_rr, dict):
                                            continue
                                        _rm_rr = _pobj_rr.get("receives_ssi")
                                        if not isinstance(_rm_rr, dict):
                                            continue
                                        for _rk_rr, _rv_rr in _rm_rr.items():
                                            if _rv_rr is None:
                                                continue
                                            try:
                                                _rk_can_rr = str(
                                                    _pe_va_r.period(str(_rk_rr))
                                                )
                                            except Exception:
                                                _rk_can_rr = str(_rk_rr)
                                            if _rk_can_rr == _p_str_r:
                                                _row_m_has[_idx_rr] = True
                                                _row_m_val[_idx_rr] = bool(_rv_rr)
                                            elif (
                                                _rk_can_rr == _yr_str_r
                                                and not _row_y_has[_idx_rr]
                                            ):
                                                _row_y_has[_idx_rr] = True
                                                _row_y_val[_idx_rr] = bool(_rv_rr)
                                    _rec_ssi_raw = np.where(
                                        _row_m_has,
                                        _row_m_val,
                                        np.where(
                                            (~_axis_rec_ssi_mask) & _row_y_has,
                                            _row_y_val,
                                            _rec_ssi_raw,
                                        ),
                                    )
                                    _rec_dir_m = (
                                        _axis_rec_ssi_mask | _row_m_has | _row_y_has
                                    )
                                else:
                                    _rec_dir_m = (
                                        (
                                            _b8_row_explicit_at(
                                                person,
                                                prev_p,
                                                "receives_ssi",
                                                branch_name=branch_name,
                                            )
                                            if prev_p in rec_ssi_input_ps
                                            else np.zeros(person.count, dtype=bool)
                                        )
                                        | _axis_rec_ssi_mask
                                        | (
                                            np.ones(person.count, dtype=bool)
                                            if (
                                                _axis_rec_ssi_all or _post_build_touched
                                            )
                                            else False
                                        )
                                    )
                                    if (
                                        prev_p.this_year in rec_ssi_input_ps
                                        and not np.all(_rec_dir_m)
                                    ):
                                        _rec_yr_m = _b8_row_explicit_at(
                                            person,
                                            prev_p.this_year,
                                            "receives_ssi",
                                            branch_name=branch_name,
                                        ) & (~_rec_dir_m)
                                        if np.any(_rec_yr_m):
                                            _rec_yr_vals = np.asarray(
                                                person(
                                                    "receives_ssi", prev_p.this_year
                                                ),
                                                dtype=bool,
                                            )
                                            _rec_ssi_raw = np.where(
                                                _rec_yr_m,
                                                _rec_yr_vals,
                                                _rec_ssi_raw,
                                            )
                                            _rec_dir_m = _rec_dir_m | _rec_yr_m
                                if not np.all(_rec_dir_m):
                                    _rec_v_obj = sim_s.tax_benefit_system.variables.get(
                                        "receives_ssi"
                                    )
                                    _rec_tp_eval = (
                                        prev_p
                                        if (
                                            _rec_v_obj is not None
                                            and _rec_v_obj.definition_period == MONTH
                                        )
                                        else prev_p.this_year
                                    )
                                    _rec_f_arr = (
                                        _b8_run_formula_gated(
                                            sim_s,
                                            _rec_v_obj,
                                            person,
                                            _rec_tp_eval,
                                            dtype=bool,
                                        )
                                        if _rec_v_obj is not None
                                        else None
                                    )
                                    if _rec_f_arr is not None:
                                        _rec_ssi_raw = np.where(
                                            _rec_dir_m, _rec_ssi_raw, _rec_f_arr
                                        )
                            prev_fed_ssi = prev_fed_ssi | _rec_ssi_raw
                        else:
                            _row_rec_ssi = np.zeros(person.count, dtype=bool)
                            _has_prev_rec_in = (
                                prev_p in rec_ssi_input_ps
                                or prev_p.this_year in rec_ssi_input_ps
                            )
                            if (
                                _has_prev_rec_in
                                and not _post_build_touched
                                and not _axis_rec_ssi_all
                                and _raw_b_in is not None
                            ):
                                _raw_people = _raw_b_in["people"]
                                _raw_keys = list(_raw_people.keys())
                                _p_ids = list(getattr(person, "ids", ()))
                                _p_str = str(prev_p)
                                _yr_str = str(prev_p.this_year)
                                if np.any(_axis_rec_ssi_mask):
                                    _axis_vals_p = np.asarray(
                                        person("receives_ssi", prev_p), dtype=bool
                                    )
                                else:
                                    _axis_vals_p = None
                                for _idx_r in range(person.count):
                                    if (
                                        _axis_vals_p is not None
                                        and _axis_rec_ssi_mask[_idx_r]
                                    ):
                                        _row_rec_ssi[_idx_r] = bool(
                                            _axis_vals_p[_idx_r]
                                        )
                                        continue
                                    _pid_r = (
                                        str(_p_ids[_idx_r])
                                        if _idx_r < len(_p_ids)
                                        else None
                                    )
                                    _base_key = (
                                        _pid_r
                                        if _pid_r in _raw_people
                                        else (
                                            _raw_keys[_idx_r % len(_raw_keys)]
                                            if _raw_keys
                                            else None
                                        )
                                    )
                                    _p_obj_r = (
                                        _raw_people.get(_base_key)
                                        if _base_key is not None
                                        else None
                                    )
                                    if not isinstance(_p_obj_r, dict):
                                        continue
                                    _rm = _p_obj_r.get("receives_ssi")
                                    if not isinstance(_rm, dict):
                                        continue
                                    from policyengine_core import periods as _pe_va

                                    _v_r = None
                                    _v_r_yr = None
                                    _has_m_k = False
                                    _has_y_k = False
                                    for _rk_rm, _rv_rm in _rm.items():
                                        if _rv_rm is None:
                                            continue
                                        try:
                                            _rk_can = str(_pe_va.period(str(_rk_rm)))
                                        except Exception:
                                            _rk_can = str(_rk_rm)
                                        if _rk_can == _p_str:
                                            _v_r = _rv_rm
                                            _has_m_k = True
                                            break
                                        elif _rk_can == _yr_str and not _has_y_k:
                                            _v_r_yr = _rv_rm
                                            _has_y_k = True
                                    if not _has_m_k:
                                        if _has_y_k:
                                            _v_r = _v_r_yr
                                        else:
                                            continue
                                    if isinstance(_v_r, str):
                                        _row_rec_ssi[_idx_r] = (
                                            _v_r.strip().lower()
                                            not in (
                                                "",
                                                "false",
                                                "0",
                                            )
                                        )
                                    else:
                                        _row_rec_ssi[_idx_r] = bool(_v_r)
                            elif prev_p in rec_ssi_input_ps:
                                _row_rec_ssi = np.asarray(
                                    person("receives_ssi", prev_p), dtype=bool
                                )
                            elif prev_p.this_year in rec_ssi_input_ps:
                                _row_rec_ssi = np.asarray(
                                    person("receives_ssi", prev_p.this_year), dtype=bool
                                )
                            prev_fed_ssi = prev_fed_ssi | _row_rec_ssi
                        prev_in_elig = prev_in_elig | prev_fed_ssi
                        if (
                            in_budget_mask is not None
                            and budget_start_period is not None
                            and prev_p.start >= budget_start_period.start
                        ):
                            prev_in_elig = prev_in_elig | in_budget_mask
                        prev_stu_age = _ssa_month_age(
                            prev_p, through_attainment_month=True
                        )
                        prev_va_age = _ssa_month_age(prev_p, day_before_rule=False)
                        prev_ft = (
                            person("is_full_time_student", prev_p.this_year)
                            & (prev_stu_age >= 12)
                            & prev_in_elig
                        )
                        prev_att = np.where(prev_reg_exp, prev_reg, prev_reg | prev_ft)
                        # Batch 8 R49 P2 #4: Earlier Virginia under-19 months
                        # skip the federal $9,730 annual student cap ONLY when
                        # they were Virginia Medicaid-only months (using VA's
                        # separate state under-19 disregard). Documented
                        # federal SSI months (explicit ssi > 0) consume the
                        # annual federal SSI student cap under POMS SI 00820.510
                        # even when the student was under 19.
                        prev_va_state_under19 = (
                            (st_t == st_vals.VA) & (prev_va_age < 19) & (~prev_fed_ssi)
                        )
                        prev_qual = (
                            is_stu_bd
                            & (prev_stu_age < stu_p.age_limit)
                            & (~prev_va_state_under19)
                            & prev_att
                            & prev_in_elig
                        )
                        if not np.any(prev_qual):
                            continue
                        prev_e = _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_qit_adjusted_earned_income", prev_p
                                ),
                                0,
                            )
                        )
                        prev_ex = np.where(
                            prev_qual,
                            np.minimum(
                                np.minimum(stu_mo, prev_e),
                                np.maximum(stu_cap - used_excl, 0.0),
                            ),
                            0.0,
                        )
                        used_excl = used_excl + prev_ex
                    cur_stu_ex = np.minimum(
                        np.minimum(stu_mo, mn_earned),
                        np.maximum(stu_cap - used_excl, 0.0),
                    )
                    mn_student_excl = np.where(
                        va_under19_full_stu,
                        mn_earned,
                        np.where(is_mn_student, cur_stu_ex, 0.0),
                    )
            mn_earned_after_student = np.maximum(mn_earned - mn_student_excl, 0.0)
            mn_irwe = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_excluded_impairment_related_work_expenses",
                        target_period,
                    ),
                    0,
                )
            )
            mn_countable_earned = np.maximum(
                mn_earned_after_student
                - mn_unused_general
                - float(ssi_ex.earned)
                - mn_irwe,
                0.0,
            ) * (1.0 - float(ssi_ex.earned_share))
            # 42 U.S.C. § 1382a(b)(4)(A), 42 CFR § 435.831(b), 20 CFR
            # § 416.1112(c)(8), 55 Pa. Code § 181.132(5), & DMAS S0820.535:
            # Blind Work Expenses (BWE) are deducted AFTER the 1/2 earned-income
            # reduction for blind applicants under age 65, OR at age 65+ when
            # the blind applicant received blind SSI payments for the month
            # before age 65 (medicaid_ltss_received_blind_payments_before_age_65,
            # governing over restrictive manual/reg text in both VA & PA) OR met
            # state-specific blind-Medicaid prior-receipt criteria:
            # - VA (DMAS S0820.535): blind Medicaid or former State plan aid to
            #   the blind for the month before age 65.
            # - PA (55 Pa. Code § 181.132(5)): received blind MA in >=1 of the
            #   12 consecutive months before age 65, OR was erroneously denied
            #   blind MA in >=1 of the 24 consecutive months before age 65.
            if np.any(stu_state_mask):
                bwe_raw = _recover_cents(
                    max_(
                        person("medicaid_ltss_blind_work_expenses", target_period),
                        0,
                    )
                )
                bwe_aged_thr = float(
                    parameters(target_period).gov.ssa.ssi.eligibility.aged_threshold
                )
                bwe_prior_ssi = person(
                    "medicaid_ltss_received_blind_payments_before_age_65",
                    target_period,
                )
                bwe_post65_va = (st_t == st_vals.VA) & (
                    bwe_prior_ssi
                    | person(
                        "va_medicaid_ltss_prior_blind_medicaid_or_state_plan_month_before_age_65",
                        target_period,
                    )
                )
                bwe_post65_pa = (st_t == st_vals.PA) & (
                    bwe_prior_ssi
                    | person(
                        "pa_medicaid_ltss_prior_blind_ma_within_12m_before_age_65",
                        target_period,
                    )
                    | person(
                        "pa_medicaid_ltss_erroneously_denied_blind_ma_within_24m_before_age_65",
                        target_period,
                    )
                )
                bwe_elig = (
                    stu_state_mask
                    & person("is_blind", target_period.this_year)
                    & (
                        (_ssa_month_age(target_period) < bwe_aged_thr)
                        | bwe_post65_va
                        | bwe_post65_pa
                    )
                )
                mn_bwe = np.where(bwe_elig, bwe_raw, 0.0)
                mn_countable_earned = np.maximum(mn_countable_earned - mn_bwe, 0.0)
            abd_mn_ci = mn_unearned - mn_unearned_disregard + mn_countable_earned

            ov_t = person("medicaid_ltss_countable_income_override", target_period)
            ov_res_t = person(
                "medicaid_ltss_countable_income_override_precision_residual",
                target_period,
            )
            direct_ci_res_t = person(
                "medicaid_ltss_countable_income_precision_residual", target_period
            )
            has_ov = ov_t >= 0
            ov64 = _with_residual64(ov_t, ov_res_t)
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
            direct_holder_override = (
                countable_h is not None
                and target_period
                in countable_h.get_input_periods(branch_name=branch_name)
            ) or (
                ind_h is not None
                and target_period in ind_h.get_input_periods(branch_name=branch_name)
            )
            ci_reformed_t = False
            if getattr(person, "simulation", None) is not None:
                from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

                ci_reformed_t = _is_var_reformed(
                    person.simulation.tax_benefit_system,
                    "medicaid_ltss_countable_income",
                    period_obj=target_period,
                )
            no_gross = (mn_earned == 0.0) & (mn_unearned_gross == 0.0)
            if ci_reformed_t:
                raw_inc_t = person("medicaid_ltss_countable_income", target_period)
                inc_t = (
                    _with_residual64(raw_inc_t, direct_ci_res_t)
                    if direct_holder_override
                    else _recover_cents(raw_inc_t)
                )
                abd_mn_ci = np.maximum(inc_t - float(ssi_ex.general), 0.0)
            elif np.any(has_ov):
                abd_mn_ci = np.where(
                    has_ov & no_gross,
                    np.maximum(ov64 - float(ssi_ex.general), 0.0),
                    abd_mn_ci,
                )
            elif direct_holder_override:
                raw_inc_t = person("medicaid_ltss_countable_income", target_period)
                inc_t = _with_residual64(raw_inc_t, direct_ci_res_t)
                per_person_direct = no_gross & (inc_t > 0.0)
                abd_mn_ci = np.where(
                    per_person_direct,
                    np.maximum(inc_t - float(ssi_ex.general), 0.0),
                    abd_mn_ci,
                )
            exp_t = person("medicaid_ltss_medically_needy_expenses", target_period)
            exp_res_t = person(
                "medicaid_ltss_medically_needy_expenses_precision_residual",
                target_period,
            )
            exp_t, exp_res_t = _b8_eval_reformed_for_non_direct(
                person,
                target_period,
                "medicaid_ltss_medically_needy_expenses",
                exp_t,
                exp_res_t,
                branch_name=branch_name,
            )
            # VA and PA only deduct medicaid_ltss_medically_needy_expenses in
            # months where explicitly supplied (preventing one-time expenses
            # from carrying across months while preserving WA carry-forward).
            exp_explicit = np.ones(person.count, dtype=bool)
            if getattr(person, "simulation", None) is not None:
                from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

                _exp_tbs = person.simulation.tax_benefit_system
                _exp_is_reformed_tp = _is_var_reformed(
                    _exp_tbs,
                    "medicaid_ltss_medically_needy_expenses",
                    period_obj=target_period,
                )
                exp_mk_h = person.get_holder(
                    "medicaid_ltss_medically_needy_expenses_explicit_marker"
                )
                exp_h = person.get_holder("medicaid_ltss_medically_needy_expenses")
                if exp_mk_h is not None and exp_mk_h.get_input_periods(
                    branch_name=branch_name
                ):
                    if target_period in set(
                        exp_mk_h.get_input_periods(branch_name=branch_name)
                    ):
                        mk_arr = exp_mk_h.get_array(
                            target_period, branch_name=branch_name
                        )
                        exp_explicit = (
                            np.asarray(mk_arr, dtype=bool)
                            if mk_arr is not None
                            else np.zeros(person.count, dtype=bool)
                        )
                        if _exp_is_reformed_tp:
                            exp_explicit = np.ones(person.count, dtype=bool)
                    elif _exp_is_reformed_tp:
                        exp_explicit = np.ones(person.count, dtype=bool)
                    else:
                        exp_explicit = np.zeros(person.count, dtype=bool)
                elif exp_h is not None and exp_h.get_input_periods(
                    branch_name=branch_name
                ):
                    has_tp = (
                        target_period
                        in exp_h.get_input_periods(branch_name=branch_name)
                    ) or _exp_is_reformed_tp
                    exp_explicit = np.full(person.count, has_tp, dtype=bool)
            coc_t = person("medicaid_ltss_cost_of_care", target_period)
            coc_res_t = person(
                "medicaid_ltss_cost_of_care_precision_residual", target_period
            )
            mn_exp64 = np.where(
                exp_explicit,
                np.maximum(_with_residual64(exp_t, exp_res_t), 0.0),
                0.0,
            )
            coc64 = np.maximum(_with_residual64(coc_t, coc_res_t), 0.0)
            return abd_mn_ci, mn_exp64, coc64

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
        cur_abd_mn_ci, cur_mn_exp64, cur_coc64 = _abd_mn_month_balance(period)
        cur_month_balance = cur_abd_mn_ci - cur_mn_exp64 - cur_coc64
        # 12VAC30-110-1080 & DMAS M1460.710(E)-(G):
        # - Institutional care expenses rendered in an acute care facility are
        #   NOT projected (only non-acute institutional stays project the
        #   Medicaid per diem rate).
        # - Projection requires combining projected institutional care expenses
        #   with qualifying prior-period unpaid medical bills still owed from
        #   before the current retroactive and prospective budget periods
        #   (va_medicaid_ltss_prior_period_unpaid_medical_bills, month-scoped).
        # - Retrospective spenddown uses actual incurred expenses (plus any
        #   qualifying prior-period unpaid bills) without unincurred projections.
        va_is_acute_hosp = ltss_is_hospital_inpatient_at(person, period, parameters)
        va_proj_coc64 = np.where(va_is_acute_hosp, 0.0, cur_coc64)
        va_ob_raw = person("va_medicaid_ltss_prior_period_unpaid_medical_bills", period)
        va_ob_res = person(
            "va_medicaid_ltss_prior_period_unpaid_medical_bills_precision_residual",
            period,
        )
        va_ob_raw, va_ob_res = _b8_eval_reformed_for_non_direct(
            person,
            period,
            "va_medicaid_ltss_prior_period_unpaid_medical_bills",
            va_ob_raw,
            va_ob_res,
            branch_name=branch_name,
        )
        va_ob_explicit = np.ones(person.count, dtype=bool)
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

            _va_ob_ref_p = _is_var_reformed(
                person.simulation.tax_benefit_system,
                "va_medicaid_ltss_prior_period_unpaid_medical_bills",
                period_obj=period,
            )
            va_ob_mk_h = person.get_holder(
                "va_medicaid_ltss_prior_period_unpaid_medical_bills_explicit_marker"
            )
            va_ob_h = person.get_holder(
                "va_medicaid_ltss_prior_period_unpaid_medical_bills"
            )
            if _va_ob_ref_p:
                va_ob_explicit = np.ones(person.count, dtype=bool)
            elif va_ob_mk_h is not None and va_ob_mk_h.get_input_periods(
                branch_name=branch_name
            ):
                if period in set(va_ob_mk_h.get_input_periods(branch_name=branch_name)):
                    ob_mk_arr = va_ob_mk_h.get_array(period, branch_name=branch_name)
                    va_ob_explicit = (
                        np.asarray(ob_mk_arr, dtype=bool)
                        if ob_mk_arr is not None
                        else np.zeros(person.count, dtype=bool)
                    )
                else:
                    va_ob_explicit = np.zeros(person.count, dtype=bool)
            elif va_ob_h is not None and va_ob_h.get_input_periods(
                branch_name=branch_name
            ):
                va_ob_explicit = np.full(
                    person.count,
                    period in va_ob_h.get_input_periods(branch_name=branch_name),
                    dtype=bool,
                )
        cur_va_old_bills64 = np.where(
            va_ob_explicit,
            np.maximum(_with_residual64(va_ob_raw, va_ob_res), 0.0),
            0.0,
        )
        # 12VAC30-110-1050, 12VAC30-110-1080, and 42 CFR § 435.831 (governing
        # over DMAS M1460.710(F); see conflict
        # us-va:medicaid-ltss-projection-combined-expenses-and-old-bills):
        # Virginia combines actually incurred institutional care expenses
        # (va_medicaid_ltss_incurred_institutional_expenses), remaining
        # projected non-acute Medicaid per diem care (va_proj_coc64), allowable
        # incurred medical expenses such as unreimbursed Medicare coinsurance
        # and premiums (cur_mn_exp64), and qualifying prior-period unpaid
        # medical bills (cur_va_old_bills64) against spenddown liability.
        cur_va_incurred_inst_raw = person(
            "va_medicaid_ltss_incurred_institutional_expenses", period
        )
        cur_va_incurred_inst_res = person(
            "va_medicaid_ltss_incurred_institutional_expenses_precision_residual",
            period,
        )
        cur_va_incurred_inst64 = np.maximum(
            _with_residual64(cur_va_incurred_inst_raw, cur_va_incurred_inst_res),
            0.0,
        )
        va_prospective_pass = np.round(
            np.maximum(
                cur_abd_mn_ci
                - cur_va_incurred_inst64
                - va_proj_coc64
                - cur_mn_exp64
                - cur_va_old_bills64,
                0.0,
            ),
            6,
        ) <= np.round(va_mn_limit, 6)
        va_retrospective_pass = np.round(
            np.maximum(
                cur_abd_mn_ci
                - cur_va_incurred_inst64
                - cur_mn_exp64
                - cur_va_old_bills64,
                0.0,
            ),
            6,
        ) <= np.round(va_mn_limit, 6)
        va_institutional_mn_eligible = (
            (state == states.VA)
            & (setting == settings.INSTITUTIONAL)
            & (va_prospective_pass | va_retrospective_pass)
        )
        pa_mn_active = (
            (state == states.PA)
            & (setting == settings.INSTITUTIONAL)
            & (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
        )
        if np.any(pa_mn_active):
            pa_raw_lens = np.clip(
                np.asarray(
                    person("pa_medicaid_ltss_mno_budget_months", period),
                    dtype=int,
                ),
                1,
                6,
            )
            pa_short_ok = np.asarray(
                person("pa_medicaid_ltss_mno_shortened_budget_permitted", period),
                dtype=bool,
            )
            pa_budget_lens = np.where(pa_short_ok, pa_raw_lens, 6)
            pa_raw_app_off_top = np.asarray(
                person("pa_medicaid_ltss_mno_application_month_offset", period),
                dtype=np.int32,
            )
            # 62 P.S. § 441.3, 55 Pa. Code § 181.12(a), and P.L. 119-21 § 71112
            # (effective Jan. 1, 2027, limiting federal retroactive coverage to
            # 2 months prior to application): a fresh application filed in
            # `period` (application_month_offset == 0) cannot start a
            # retroactive budget earlier than 3 months prior in 2026 or 2 months
            # prior in 2027+.
            pa_start_offsets = np.clip(
                np.asarray(
                    person("pa_medicaid_ltss_mno_budget_start_offset", period),
                    dtype=int,
                ),
                0,
                np.maximum(pa_budget_lens - 1, 0),
            )
            if np.any(pa_raw_app_off_top >= 0):
                for _ao_v in sorted(
                    {int(v) for v in pa_raw_app_off_top[pa_raw_app_off_top >= 0]}
                ):
                    _ao_p = period.offset(-_ao_v, "month")
                    _ao_max_retro = int(
                        parameters(
                            _ao_p
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.pa.medically_needy.retroactive_coverage_months
                    )
                    pa_start_offsets = np.where(
                        pa_raw_app_off_top == _ao_v,
                        np.minimum(pa_start_offsets, _ao_v + _ao_max_retro),
                        pa_start_offsets,
                    )
            pa_budget_balance = np.zeros(person.count, dtype=np.float64)
            pa_budget_limit = np.zeros(person.count, dtype=np.float64)
            pa_sim = getattr(person, "simulation", None)
            pa_tbs = pa_sim.tax_benefit_system if pa_sim is not None else None
            pa_set_h = (
                person.get_holder("medicaid_ltss_setting")
                if pa_sim is not None
                else None
            )
            pa_set_input_periods = (
                set(pa_set_h.get_input_periods(branch_name=branch_name))
                if pa_set_h is not None
                else set()
            )
            pa_set_var = (
                pa_tbs.variables.get("medicaid_ltss_setting")
                if pa_tbs is not None
                else None
            )
            pa_set_has_decl = bool(
                pa_set_var is not None
                and (
                    getattr(pa_set_var, "adds", None)
                    or getattr(pa_set_var, "subtracts", None)
                )
            )
            limit_cache = {0: float(p.pa.medically_needy.income_level)}
            unique_windows = {
                (int(pa_start_offsets[i]), int(pa_budget_lens[i]))
                for i in np.flatnonzero(pa_mn_active)
            }
            for start_off, b_len in unique_windows:
                win_mask = (
                    pa_mn_active
                    & (pa_start_offsets == start_off)
                    & (pa_budget_lens == b_len)
                )
                win_start_period = period.offset(-start_off, "month")
                win_bal = np.zeros(person.count, dtype=np.float64)
                win_discharged = np.zeros(person.count, dtype=bool)
                _prev_months = sorted(
                    {
                        _pm
                        for pp in pa_set_input_periods
                        if pp.start < win_start_period.start
                        for _pm in (
                            pp.get_subperiods(MONTH)
                            if (pp.unit != MONTH or pp.size != 1)
                            else [pp]
                        )
                        if _pm.start < win_start_period.start
                    },
                    key=lambda pm: pm.start,
                )
                pa_hosp_h = (
                    person.get_holder("medicaid_ltss_is_hospital_inpatient")
                    if getattr(person, "simulation", None) is not None
                    else None
                )
                pa_hosp_in_ps = (
                    set(pa_hosp_h.get_input_periods(branch_name=branch_name))
                    & set(pa_hosp_h.get_known_periods(branch_name=branch_name))
                    if pa_hosp_h is not None
                    else set()
                )

                def _pa_row_explicit_for_period(var_nm, holder, pp):
                    n_p = person.count
                    if holder is None or pa_sim is None:
                        return np.ones(n_p, dtype=bool)
                    cur_s = pa_sim
                    anc_b = []
                    while cur_s is not None:
                        b_n = getattr(cur_s, "branch_name", "default")
                        if b_n not in anc_b:
                            anc_b.append(b_n)
                        cur_s = getattr(cur_s, "parent_branch", None)
                    for ab in anc_b:
                        if (
                            ab != "default"
                            and holder._get_array_from_storage(pp, ab) is not None
                        ):
                            return np.ones(n_p, dtype=bool)
                    rec_set = getattr(holder, "_ltss_set_inputs", None)
                    if rec_set and any((ab, pp) in rec_set for ab in anc_b):
                        return np.ones(n_p, dtype=bool)
                    sit_in = getattr(pa_sim, "situation_input", None)
                    if not isinstance(sit_in, dict):
                        sit_in = getattr(pa_sim, "_ltss_builder_input", None)
                    sit_p = sit_in.get("people", {}) if isinstance(sit_in, dict) else {}
                    pids = list(getattr(person, "ids", ()))
                    if len(pids) != n_p or not sit_p:
                        if (
                            var_nm == "medicaid_ltss_setting"
                            and getattr(pp, "unit", None) == "month"
                            and getattr(pp, "size", None) == 1
                        ):
                            from policyengine_us.tools.ltss_mn_inputs import (
                                CARRY_SYNTH_BITMASK_VAR,
                                SETTING_EXPLICIT_BIT,
                            )

                            if (
                                CARRY_SYNTH_BITMASK_VAR
                                in pa_sim.tax_benefit_system.variables
                            ):
                                bm_h_st = person.get_holder(CARRY_SYNTH_BITMASK_VAR)
                                if bm_h_st is not None:
                                    bm_arr_st = bm_h_st.get_array(
                                        pp, branch_name=branch_name
                                    )
                                    if bm_arr_st is not None:
                                        return (
                                            np.asarray(bm_arr_st, dtype=np.int64)
                                            & SETTING_EXPLICIT_BIT
                                        ) != 0
                        arr_fb = holder.get_array(pp, branch_name=branch_name)
                        if (
                            arr_fb is not None
                            and hasattr(arr_fb, "possible_values")
                            and hasattr(arr_fb.possible_values, "UNKNOWN")
                        ):
                            return (
                                np.asarray(arr_fb)
                                != arr_fb.possible_values.UNKNOWN.index
                            )
                        return np.ones(n_p, dtype=bool)
                    from policyengine_core import periods as _pa_pe_periods

                    raw_def = (
                        getattr(pa_sim, "default_input_period", None)
                        or getattr(pa_sim, "_ltss_builder_default_period", None)
                        or getattr(pa_sim, "default_calculation_period", None)
                    )
                    def_p = None
                    if raw_def is not None:
                        try:
                            def_p = _pa_pe_periods.period(str(raw_def))
                        except Exception:
                            def_p = None
                    bkeys = list(sit_p.keys())
                    nb = len(bkeys)
                    is_ax = (
                        nb > 0
                        and n_p >= nb
                        and n_p % nb == 0
                        and all(
                            pids[i] == f"{bkeys[i % nb]}{i // nb}" for i in range(n_p)
                        )
                    )
                    rmask = np.zeros(n_p, dtype=bool)
                    any_found = False
                    for idx, pid in enumerate(pids):
                        opid = bkeys[idx % nb] if is_ax else pid
                        pd = sit_p.get(opid)
                        if not isinstance(pd, dict) or var_nm not in pd:
                            continue
                        vin = pd.get(var_nm)
                        if vin is None:
                            continue
                        if isinstance(vin, dict):
                            for k_str, val in vin.items():
                                if val is None:
                                    continue
                                try:
                                    pk = _pa_pe_periods.period(str(k_str))
                                except Exception:
                                    continue
                                if pk == pp:
                                    rmask[idx] = True
                                    any_found = True
                                    break
                        elif def_p is not None and def_p == pp:
                            rmask[idx] = True
                            any_found = True
                    if is_ax and isinstance(sit_in, dict):
                        axes = sit_in.get("axes")
                        if isinstance(axes, (list, tuple)):
                            for grp in axes:
                                if not isinstance(grp, (list, tuple)):
                                    continue
                                for ax in grp:
                                    if (
                                        isinstance(ax, dict)
                                        and ax.get("name") == var_nm
                                    ):
                                        try:
                                            ap = _pa_pe_periods.period(
                                                str(ax.get("period") or raw_def)
                                            )
                                        except Exception:
                                            ap = None
                                        if ap == pp:
                                            ai = int(ax.get("index", 0))
                                            if 0 <= ai < nb:
                                                rmask[ai::nb] = True
                                                any_found = True
                    return rmask if any_found else np.ones(n_p, dtype=bool)

                def _pa_is_acute_at(p_chk):
                    return ltss_is_hospital_inpatient_at(person, p_chk, parameters)

                def _pa_setting_at(p_chk):
                    return ltss_setting_at(person, p_chk)

                for prev_p in _prev_months:
                    prev_set = _pa_setting_at(prev_p)
                    prev_acute = _pa_is_acute_at(prev_p)
                    prev_set_reformed = pa_set_has_decl or (
                        pa_set_var is not None
                        and pa_set_var.get_formula(prev_p) is not None
                    )
                    if prev_set_reformed:
                        prev_set_explicit = np.ones(person.count, dtype=bool)
                    else:
                        prev_set_explicit = np.zeros(person.count, dtype=bool)
                        for pp in pa_set_input_periods:
                            if pp.contains(prev_p):
                                prev_set_explicit = (
                                    prev_set_explicit
                                    | _pa_row_explicit_for_period(
                                        "medicaid_ltss_setting", pa_set_h, pp
                                    )
                                )
                    prev_non_acute_inst = (
                        (prev_set == prev_set.possible_values.INSTITUTIONAL)
                        & (~prev_acute)
                        & (prev_set_explicit | (~win_discharged))
                    )
                    prev_disc = (prev_set == prev_set.possible_values.HCBS) | (
                        prev_set == prev_set.possible_values.NONE
                    )
                    win_discharged = np.where(
                        prev_non_acute_inst, False, win_discharged | prev_disc
                    )
                _win_prem_list = []
                _win_noncov_list = []
                _win_exp_list = []
                for k in range(b_len):
                    rel = k - start_off
                    m_period = period.offset(rel, "month")
                    m_ci, m_exp, m_coc = _abd_mn_month_balance(
                        m_period,
                        in_budget_mask=win_mask,
                        budget_start_period=win_start_period,
                    )
                    # 42 CFR § 435.831(g)(1), (i)(2) & 55 Pa. Code § 181.14(e)(7):
                    # institutional care expenses are projected only for non-acute
                    # institutional stays, NOT acute-care hospital inpatient months
                    # or months after a documented discharge to HCBS/community
                    # (preserving discharged status across subsequent unspecified
                    # months — including Core carry-over from a prior acute-only
                    # hospital month — until an explicit non-acute INSTITUTIONAL
                    # readmission).
                    m_set = _pa_setting_at(m_period)
                    m_is_acute = _pa_is_acute_at(m_period)
                    m_set_reformed_in_m = pa_set_has_decl or (
                        pa_set_var is not None
                        and pa_set_var.get_formula(m_period) is not None
                    )
                    if m_set_reformed_in_m:
                        m_set_explicit = np.ones(person.count, dtype=bool)
                    else:
                        m_set_explicit = np.zeros(person.count, dtype=bool)
                        for pp in pa_set_input_periods:
                            if pp.contains(m_period):
                                m_set_explicit = (
                                    m_set_explicit
                                    | _pa_row_explicit_for_period(
                                        "medicaid_ltss_setting", pa_set_h, pp
                                    )
                                )
                    m_is_non_acute_inst = (
                        (m_set == m_set.possible_values.INSTITUTIONAL)
                        & (~m_is_acute)
                        & (m_set_explicit | (~win_discharged))
                    )
                    m_is_disc = (m_set == m_set.possible_values.HCBS) | (
                        m_set == m_set.possible_values.NONE
                    )
                    win_discharged = np.where(
                        m_is_non_acute_inst, False, win_discharged | m_is_disc
                    )
                    m_coc_eff = np.where(m_is_acute | win_discharged, 0.0, m_coc)
                    m_prem = _recover_cents(
                        max_(
                            person(
                                "pa_medicaid_ltss_mno_health_insurance_premiums",
                                m_period,
                            ),
                            0,
                        )
                    )
                    m_noncov = _recover_cents(
                        max_(
                            person(
                                "pa_medicaid_ltss_mno_noncovered_medical_expenses",
                                m_period,
                            ),
                            0,
                        )
                    )
                    _win_prem_list.append((m_period, m_prem))
                    _win_noncov_list.append((m_period, m_noncov))
                    _win_exp_list.append((m_period, m_exp))
                    win_bal = win_bal + (m_ci - m_prem - m_noncov - m_exp - m_coc_eff)
                # Candidate: us-pa:medicaid-ltss-prior-medical-expenses-three-month-cutoff
                # 62 P.S. § 441.3 (Act 42 of 2005), 42 CFR § 435.831(d), (f)(3),
                # and 55 Pa. Code § 181.14(d)(1)(iv): deduct qualifying unpaid
                # medical expenses incurred on or after the first day of the
                # third month before the month of application (`period.offset(-3)`),
                # regardless of prior care setting (including acute hospital stays),
                # provided they were NOT previously deducted to establish MNO
                # eligibility in an earlier non-acute institutional budget period.
                if pa_sim is not None:
                    _pa_exp_h = person.get_holder(
                        "medicaid_ltss_medically_needy_expenses"
                    )
                    _pa_exp_mk_h = (
                        person.get_holder(
                            "medicaid_ltss_medically_needy_expenses_explicit_marker"
                        )
                        if "medicaid_ltss_medically_needy_expenses_explicit_marker"
                        in pa_sim.tax_benefit_system.variables
                        else None
                    )
                    _pa_exp_in_ps = (
                        set(_pa_exp_h.get_input_periods(branch_name=branch_name))
                        if _pa_exp_h is not None
                        else set()
                    )
                    _pa_exp_mk_ps = (
                        set(_pa_exp_mk_h.get_input_periods(branch_name=branch_name))
                        if _pa_exp_mk_h is not None
                        else set()
                    )
                    _raw_app_off = np.asarray(
                        person("pa_medicaid_ltss_mno_application_month_offset", period),
                        dtype=np.int32,
                    )
                    _eff_app_off = np.where(
                        _raw_app_off >= 0,
                        _raw_app_off,
                        start_off,
                    )
                    _app_off_vals = sorted(
                        {int(_eff_app_off[i]) for i in np.flatnonzero(win_mask)}
                    )
                    _max_app_off = max(_app_off_vals) if _app_off_vals else start_off
                    _earliest_cutoff = period.offset(-(_max_app_off + 3), "month")
                    # Collect ALL pre-budget expense months before win_start_period
                    # (including formula-reformed premiums/noncovered/covered bills
                    # under 55 Pa. Code § 181.14(e)(1), (4), (5)-(6)).
                    _pa_prem_h = person.get_holder(
                        "pa_medicaid_ltss_mno_health_insurance_premiums"
                    )
                    _pa_prem_in_ps = (
                        set(_pa_prem_h.get_input_periods(branch_name=branch_name))
                        if _pa_prem_h is not None
                        else set()
                    )
                    _pa_nc_h = person.get_holder(
                        "pa_medicaid_ltss_mno_noncovered_medical_expenses"
                    )
                    _pa_nc_in_ps = (
                        set(_pa_nc_h.get_input_periods(branch_name=branch_name))
                        if _pa_nc_h is not None
                        else set()
                    )
                    _cand_month_set = set()
                    _min_scan_floor = win_start_period.offset(-24, "month")
                    for _raw_ep in (
                        _pa_exp_in_ps | _pa_exp_mk_ps | _pa_prem_in_ps | _pa_nc_in_ps
                    ):
                        if _raw_ep.start >= win_start_period.start:
                            continue
                        if _raw_ep.unit == MONTH and _raw_ep.size == 1:
                            if _raw_ep.start >= _min_scan_floor.start:
                                _cand_month_set.add(_raw_ep)
                        else:
                            _m_it = _raw_ep.first_month
                            _m_end = _raw_ep.last_month
                            if _m_it.start < _min_scan_floor.start:
                                _m_it = _min_scan_floor
                            while (
                                _m_it.start <= _m_end.start
                                and _m_it.start < win_start_period.start
                            ):
                                _cand_month_set.add(_m_it)
                                _m_it = _m_it.offset(1, "month")
                    from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

                    _pa_any_exp_reformed = any(
                        pa_tbs is not None
                        and _is_var_reformed(pa_tbs, _vn_pa, period_obj=None)
                        for _vn_pa in (
                            "pa_medicaid_ltss_mno_health_insurance_premiums",
                            "pa_medicaid_ltss_mno_noncovered_medical_expenses",
                            "medicaid_ltss_medically_needy_expenses",
                        )
                    )
                    if _pa_any_exp_reformed:
                        _m_rf = (
                            _earliest_cutoff
                            if _earliest_cutoff.start >= _min_scan_floor.start
                            else _min_scan_floor
                        )
                        _pa_ao_h = person.get_holder(
                            "pa_medicaid_ltss_mno_application_month_offset"
                        )
                        _pa_ao_in_ps = (
                            set(_pa_ao_h.get_input_periods(branch_name=branch_name))
                            if _pa_ao_h is not None
                            else set()
                        )
                        _pa_ao_reformed = bool(
                            pa_tbs is not None
                            and _is_var_reformed(
                                pa_tbs,
                                "pa_medicaid_ltss_mno_application_month_offset",
                                period_obj=win_start_period,
                            )
                        )
                        _pa_rf_anchor_ps = set(pa_set_input_periods) | _pa_ao_in_ps
                        if _pa_ao_reformed or not _pa_rf_anchor_ps:
                            _m_rf = _min_scan_floor
                        else:
                            for _rf_ap in _pa_rf_anchor_ps:
                                _rf_fm = _rf_ap.first_month
                                _rf_ao_vals = np.asarray(
                                    person(
                                        "pa_medicaid_ltss_mno_application_month_offset",
                                        _rf_fm,
                                    ),
                                    dtype=np.int32,
                                )
                                if _rf_ao_vals.size > 0 and np.any(_rf_ao_vals > 0):
                                    _rf_max_ao = int(np.max(_rf_ao_vals))
                                else:
                                    _rf_max_ao = 0
                                _rf_cand_cut = _rf_fm.offset(-(_rf_max_ao + 3), "month")
                                if _rf_cand_cut.start < _m_rf.start:
                                    _m_rf = (
                                        _rf_cand_cut
                                        if _rf_cand_cut.start >= _min_scan_floor.start
                                        else _min_scan_floor
                                    )
                        while _m_rf.start < win_start_period.start:
                            _cand_month_set.add(_m_rf)
                            _m_rf = _m_rf.offset(1, "month")
                    _pre_candidates = []
                    _pre_noncov_candidates = []
                    _pre_prem_candidates = []
                    for _pre_p in sorted(_cand_month_set, key=lambda _p: _p.start):
                        _pre_is_ref = pa_tbs is not None and _is_var_reformed(
                            pa_tbs,
                            "medicaid_ltss_medically_needy_expenses",
                            period_obj=_pre_p,
                        )
                        if _pre_p in _pa_exp_mk_ps:
                            _pre_exp_m = np.asarray(
                                person(
                                    "medicaid_ltss_medically_needy_expenses_explicit_marker",
                                    _pre_p,
                                ),
                                dtype=bool,
                            )
                        elif _pre_is_ref or any(
                            _ep.contains(_pre_p) for _ep in _pa_exp_in_ps
                        ):
                            _pre_exp_m = np.ones(person.count, dtype=bool)
                        else:
                            _pre_exp_m = np.zeros(person.count, dtype=bool)
                        _pre_exp_val = np.where(
                            _pre_exp_m,
                            _with_residual64(
                                max_(
                                    person(
                                        "medicaid_ltss_medically_needy_expenses", _pre_p
                                    ),
                                    0,
                                ),
                                person(
                                    "medicaid_ltss_medically_needy_expenses_precision_residual",
                                    _pre_p,
                                ),
                            ),
                            0.0,
                        )
                        # Batch 8 R54 P2 #1: When one applicant supplies a direct
                        # pre-budget bill alongside a reformed expense formula,
                        # evaluate the formula fallback for non-direct rows.
                        if _pre_is_ref and not np.all(_pre_exp_m):
                            _pa_sim_ref = getattr(person, "simulation", None)
                            _pa_exp_vobj = (
                                pa_tbs.variables.get(
                                    "medicaid_ltss_medically_needy_expenses"
                                )
                                if pa_tbs is not None
                                else None
                            )
                            _ref_pre_arr = (
                                _b8_run_formula_gated(
                                    _pa_sim_ref,
                                    _pa_exp_vobj,
                                    person,
                                    _pre_p,
                                    dtype=np.float64,
                                )
                                if _pa_sim_ref is not None and _pa_exp_vobj is not None
                                else None
                            )
                            if _ref_pre_arr is not None:
                                _pre_exp_val = np.where(
                                    _pre_exp_m,
                                    _pre_exp_val,
                                    np.maximum(_ref_pre_arr, 0.0),
                                )
                        if np.any(_pre_exp_val > 0.0):
                            _pre_candidates.append((_pre_p, _pre_exp_val))
                        _pre_nc_val = _recover_cents(
                            max_(
                                person(
                                    "pa_medicaid_ltss_mno_noncovered_medical_expenses",
                                    _pre_p,
                                ),
                                0,
                            )
                        )
                        if np.any(_pre_nc_val > 0.0):
                            _pre_noncov_candidates.append((_pre_p, _pre_nc_val))
                        _pre_prem_val = _recover_cents(
                            max_(
                                person(
                                    "pa_medicaid_ltss_mno_health_insurance_premiums",
                                    _pre_p,
                                ),
                                0,
                            )
                        )
                        if np.any(_pre_prem_val > 0.0):
                            _pre_prem_candidates.append((_pre_p, _pre_prem_val))
                    _has_win_any_exp = False
                    for _, _v_exp in _win_prem_list + _win_noncov_list + _win_exp_list:
                        if np.any(_v_exp > 0.0):
                            _has_win_any_exp = True
                            break
                    if (
                        _pre_candidates
                        or _pre_noncov_candidates
                        or _pre_prem_candidates
                        or _has_win_any_exp
                    ):
                        # Check whether any earlier institutional MNO budget
                        # period starting before win_start_period already needed
                        # each pre-budget or overlapping in-window premium,
                        # noncovered service, or covered bill to establish
                        # eligibility (55 Pa. Code § 181.14(d)(1)(iv), (e)(1)-(7)).
                        _pre_rem = [val.copy() for _, val in _pre_candidates]
                        _pre_nc_rem = [val.copy() for _, val in _pre_noncov_candidates]
                        _pre_prem_rem = [val.copy() for _, val in _pre_prem_candidates]
                        _win_prem_rem = [val.copy() for _, val in _win_prem_list]
                        _win_nc_rem = [val.copy() for _, val in _win_noncov_list]
                        _win_exp_rem = [val.copy() for _, val in _win_exp_list]
                        _tracked_prem_ps = {p for p, _ in _pre_prem_candidates} | {
                            p for p, _ in _win_prem_list
                        }
                        _tracked_nc_ps = {p for p, _ in _pre_noncov_candidates} | {
                            p for p, _ in _win_noncov_list
                        }
                        _tracked_exp_ps = {p for p, _ in _pre_candidates} | {
                            p for p, _ in _win_exp_list
                        }
                        _ext_prem_rem_map = {}
                        _ext_nc_rem_map = {}
                        _ext_exp_rem_map = {}
                        _win_pos_ps = []
                        for _p_w, _v_w in (
                            _win_prem_list + _win_noncov_list + _win_exp_list
                        ):
                            if np.any(_v_w > 0.0):
                                _win_pos_ps.append(_p_w)
                        _all_pre_ps = (
                            [p for p, _ in _pre_candidates]
                            + [p for p, _ in _pre_noncov_candidates]
                            + [p for p, _ in _pre_prem_candidates]
                            + _win_pos_ps
                        )
                        _earliest_pre = min(_all_pre_ps, key=lambda _p: _p.start)
                        _scan_start = _earliest_pre.offset(-5, "month")
                        _pa_set_has_formula = bool(
                            pa_set_has_decl
                            or (
                                pa_set_var is not None
                                and pa_set_var.get_formula(win_start_period) is not None
                            )
                        )
                        _q_months = []
                        _q_cur = _scan_start
                        while _q_cur.start < period.start:
                            _q_upper_bound = period.start
                            _q_has_dated_formula = pa_set_var is not None and any(
                                pa_set_var.get_formula(_q_cur.offset(_sk, "month"))
                                is not None
                                for _sk in range(6)
                                if _q_cur.offset(_sk, "month").start < _q_upper_bound
                            )
                            if (
                                _pa_set_has_formula
                                or _q_has_dated_formula
                                or any(
                                    pp.contains(_q_cur.offset(_sk, "month"))
                                    for _sk in range(6)
                                    if _q_cur.offset(_sk, "month").start
                                    < _q_upper_bound
                                    for pp in pa_set_input_periods
                                )
                            ):
                                _q_months.append(_q_cur)
                            _q_cur = _q_cur.offset(1, "month")
                        _cur_ord_pa_all = period.start.year * 12 + (
                            period.start.month - 1
                        )
                        _cur_app_ord_pa = _cur_ord_pa_all - _eff_app_off
                        # Batch 8 R51 P2 #2 (55 Pa. Code § 181.14): Discover all
                        # qualifying prior budgets first, then replay them in
                        # chronological application/filing order (not budget
                        # start order) so an earlier September filing (Sep-Feb
                        # budget) consumes bills before a later October filing
                        # whose retroactive budget started in July.
                        _q_replay_queue = []
                        for _q_p in _q_months:
                            _q_same_start = _q_p == win_start_period
                            _q_set = _pa_setting_at(_q_p)
                            _q_is_ac = _pa_is_acute_at(_q_p)
                            _q_non_acute = (
                                (_q_set == _q_set.possible_values.INSTITUTIONAL)
                                & (~_q_is_ac)
                                & (
                                    person("medicaid_ltss_financial_pathway", _q_p)
                                    == pathways.INSTITUTIONAL_MEDICALLY_NEEDY
                                )
                            )
                            _q_off = np.clip(
                                np.asarray(
                                    person(
                                        "pa_medicaid_ltss_mno_budget_start_offset", _q_p
                                    ),
                                    dtype=np.int32,
                                ),
                                0,
                                5,
                            )
                            # Batch 8 R45 P2 #1: verify financial eligibility at
                            # _q_p BEFORE selecting _q_p as the qualifying month
                            # so a non-acute budget starting in March (failing
                            # resources) still discovers a later qualifying
                            # month (e.g. May) inside the same 6-month budget.
                            _q_start_cand = _q_non_acute & win_mask & (_q_off == 0)
                            if np.any(_q_start_cand):
                                _q_p_fin_ok = np.asarray(
                                    person(
                                        "medicaid_ltss_csra_resource_eligible", _q_p
                                    ),
                                    dtype=bool,
                                ) & np.asarray(
                                    person("medicaid_ltss_home_equity_eligible", _q_p),
                                    dtype=bool,
                                )
                                _q_is_start = _q_start_cand & _q_p_fin_ok
                            else:
                                _q_is_start = _q_start_cand
                            # Batch 8 R43 P2 #1 / R45 P2 #1: also discover prior
                            # budgets that began in acute hospital care,
                            # pre-admission, or resource-ineligible non-acute
                            # care at _q_p and qualified in a subsequent
                            # non-acute MNO month _q_p + k whose effective
                            # budget_start_offset == k.
                            _q_other_start = win_mask & (~_q_is_start)
                            _q_qual_month_for_ac = {}
                            if np.any(_q_other_start):
                                _q_scan_cap = period.start
                                for _ak in range(1, 6):
                                    _ap = _q_p.offset(_ak, "month")
                                    if _ap.start >= _q_scan_cap:
                                        break
                                    _ap_set = _pa_setting_at(_ap)
                                    _ap_na = (
                                        (
                                            _ap_set
                                            == _ap_set.possible_values.INSTITUTIONAL
                                        )
                                        & (~_pa_is_acute_at(_ap))
                                        & (
                                            person(
                                                "medicaid_ltss_financial_pathway", _ap
                                            )
                                            == pathways.INSTITUTIONAL_MEDICALLY_NEEDY
                                        )
                                    )
                                    _ap_short = np.asarray(
                                        person(
                                            "pa_medicaid_ltss_mno_shortened_budget_permitted",
                                            _ap,
                                        ),
                                        dtype=bool,
                                    )
                                    _ap_raw_len = np.clip(
                                        np.asarray(
                                            person(
                                                "pa_medicaid_ltss_mno_budget_months",
                                                _ap,
                                            ),
                                            dtype=np.int32,
                                        ),
                                        1,
                                        6,
                                    )
                                    _ap_blen = np.where(_ap_short, _ap_raw_len, 6)
                                    _ap_off = np.clip(
                                        np.asarray(
                                            person(
                                                "pa_medicaid_ltss_mno_budget_start_offset",
                                                _ap,
                                            ),
                                            dtype=np.int32,
                                        ),
                                        0,
                                        np.maximum(_ap_blen - 1, 0),
                                    )
                                    _ap_ao = np.asarray(
                                        person(
                                            "pa_medicaid_ltss_mno_application_month_offset",
                                            _ap,
                                        ),
                                        dtype=np.int32,
                                    )
                                    if np.any(_ap_ao >= 0):
                                        for _aav in sorted(
                                            {int(v) for v in _ap_ao[_ap_ao >= 0]}
                                        ):
                                            _aap = _ap.offset(-_aav, "month")
                                            _aam = int(
                                                parameters(
                                                    _aap
                                                ).gov.hhs.medicaid.eligibility.long_term_care.financial.pa.medically_needy.retroactive_coverage_months
                                            )
                                            _ap_off = np.where(
                                                _ap_ao == _aav,
                                                np.minimum(_ap_off, _aav + _aam),
                                                _ap_off,
                                            )
                                    _ac_cand = (
                                        _q_other_start & _ap_na & (_ap_off == _ak)
                                    )
                                    if np.any(_ac_cand):
                                        _ap_fin_sel = np.asarray(
                                            person(
                                                "medicaid_ltss_csra_resource_eligible",
                                                _ap,
                                            ),
                                            dtype=bool,
                                        ) & np.asarray(
                                            person(
                                                "medicaid_ltss_home_equity_eligible",
                                                _ap,
                                            ),
                                            dtype=bool,
                                        )
                                        _ac_hit = _ac_cand & _ap_fin_sel
                                        if np.any(_ac_hit):
                                            _q_is_start = _q_is_start | _ac_hit
                                            _q_qual_month_for_ac[_ap] = _ac_hit
                                            _q_other_start = _q_other_start & (~_ac_hit)
                            if not np.any(_q_is_start):
                                continue
                            _q_short = np.asarray(
                                person(
                                    "pa_medicaid_ltss_mno_shortened_budget_permitted",
                                    _q_p,
                                ),
                                dtype=bool,
                            )
                            _q_raw_len = np.clip(
                                np.asarray(
                                    person("pa_medicaid_ltss_mno_budget_months", _q_p),
                                    dtype=np.int32,
                                ),
                                1,
                                6,
                            )
                            for _ap_l, _ac_m_l in _q_qual_month_for_ac.items():
                                _q_short = np.where(
                                    _ac_m_l,
                                    np.asarray(
                                        person(
                                            "pa_medicaid_ltss_mno_shortened_budget_permitted",
                                            _ap_l,
                                        ),
                                        dtype=bool,
                                    ),
                                    _q_short,
                                )
                                _q_raw_len = np.where(
                                    _ac_m_l,
                                    np.clip(
                                        np.asarray(
                                            person(
                                                "pa_medicaid_ltss_mno_budget_months",
                                                _ap_l,
                                            ),
                                            dtype=np.int32,
                                        ),
                                        1,
                                        6,
                                    ),
                                    _q_raw_len,
                                )
                            _q_lens = np.where(_q_short, _q_raw_len, 6)
                            for _q_len in {
                                int(_q_lens[i]) for i in np.flatnonzero(_q_is_start)
                            }:
                                _q_row_m = _q_is_start & (_q_lens == _q_len)
                                _q_end_p = _q_p.offset(_q_len, "month")
                                # Batch 8 R44 P2 #2 / R45 P2 #3 / R49 P2 #1 / R52 P2 #1:
                                # Always resolve any prior Medicaid application
                                # filing month inside [_q_p, _q_end_p) preceding
                                # _cur_app_ord_pa (even when the current month
                                # relies on the documented default offset -1) so
                                # replay ordering always uses filing month before
                                # budget start. Enforce _q_had_prior_app whenever
                                # _q_same_start or _raw_app_off >= 0.
                                _q_had_prior_app = np.zeros(person.count, dtype=bool)
                                _q_filing_ord_vec = np.full(
                                    person.count, 10**9, dtype=np.int64
                                )
                                for _qk_pa in range(_q_len):
                                    _qm_pa = _q_p.offset(_qk_pa, "month")
                                    if _qm_pa.start >= period.start:
                                        break
                                    _qm_pa_ao = np.asarray(
                                        person(
                                            "pa_medicaid_ltss_mno_application_month_offset",
                                            _qm_pa,
                                        ),
                                        dtype=np.int32,
                                    )
                                    _qm_pa_ord = _qm_pa.start.year * 12 + (
                                        _qm_pa.start.month - 1
                                    )
                                    _qm_pa_prior_filing = (_qm_pa_ao >= 0) & (
                                        (_qm_pa_ord - _qm_pa_ao) < _cur_app_ord_pa
                                    )
                                    if np.any(_qm_pa_prior_filing):
                                        _qm_pa_sh = np.asarray(
                                            person(
                                                "pa_medicaid_ltss_mno_shortened_budget_permitted",
                                                _qm_pa,
                                            ),
                                            dtype=bool,
                                        )
                                        _qm_pa_rl = np.clip(
                                            np.asarray(
                                                person(
                                                    "pa_medicaid_ltss_mno_budget_months",
                                                    _qm_pa,
                                                ),
                                                dtype=np.int32,
                                            ),
                                            1,
                                            6,
                                        )
                                        _qm_pa_bl = np.where(_qm_pa_sh, _qm_pa_rl, 6)
                                        _qm_pa_so = np.clip(
                                            np.asarray(
                                                person(
                                                    "pa_medicaid_ltss_mno_budget_start_offset",
                                                    _qm_pa,
                                                ),
                                                dtype=np.int32,
                                            ),
                                            0,
                                            np.maximum(_qm_pa_bl - 1, 0),
                                        )
                                        for _pav in sorted(
                                            {int(v) for v in _qm_pa_ao[_qm_pa_ao >= 0]}
                                        ):
                                            _pap = _qm_pa.offset(-_pav, "month")
                                            _pam = int(
                                                parameters(
                                                    _pap
                                                ).gov.hhs.medicaid.eligibility.long_term_care.financial.pa.medically_needy.retroactive_coverage_months
                                            )
                                            _qm_pa_so = np.where(
                                                _qm_pa_ao == _pav,
                                                np.minimum(_qm_pa_so, _pav + _pam),
                                                _qm_pa_so,
                                            )
                                        _qm_hit_app = _qm_pa_prior_filing & (
                                            _qm_pa_so == _qk_pa
                                        )
                                        _q_had_prior_app = (
                                            _q_had_prior_app | _qm_hit_app
                                        )
                                        _q_filing_ord_vec = np.where(
                                            _qm_hit_app,
                                            np.minimum(
                                                _q_filing_ord_vec,
                                                (_qm_pa_ord - _qm_pa_ao).astype(
                                                    np.int64
                                                ),
                                            ),
                                            _q_filing_ord_vec,
                                        )
                                if _q_same_start:
                                    _q_row_m = _q_row_m & _q_had_prior_app
                                elif np.any(_raw_app_off >= 0):
                                    _q_row_m = _q_row_m & (
                                        (_raw_app_off < 0) | _q_had_prior_app
                                    )
                                if not np.any(_q_row_m):
                                    continue
                                _qp_ord_def = _q_p.start.year * 12 + (
                                    _q_p.start.month - 1
                                )
                                _q_sort_ord = np.where(
                                    _q_filing_ord_vec < 10**9,
                                    _q_filing_ord_vec,
                                    _qp_ord_def,
                                )
                                for _ord_v in sorted(
                                    {
                                        int(_q_sort_ord[i])
                                        for i in np.flatnonzero(_q_row_m)
                                    }
                                ):
                                    _q_replay_queue.append(
                                        (
                                            _ord_v,
                                            _qp_ord_def,
                                            _q_p,
                                            _q_len,
                                            _q_row_m & (_q_sort_ord == _ord_v),
                                            dict(_q_qual_month_for_ac),
                                            _q_had_prior_app.copy(),
                                        )
                                    )
                        _exp_prior_spans = []
                        for _rq_it in _q_replay_queue:
                            _rq_exp_m = _rq_it[4] & _rq_it[6]
                            if np.any(_rq_exp_m):
                                _exp_prior_spans.append(
                                    (
                                        _rq_it[2],
                                        _rq_it[2].offset(_rq_it[3], "month"),
                                        _rq_exp_m,
                                    )
                                )
                        for (
                            _,
                            _,
                            _q_p,
                            _q_len,
                            _q_row_m,
                            _q_qual_month_for_ac,
                            _q_had_app_m,
                        ) in sorted(_q_replay_queue, key=lambda _it: (_it[0], _it[1])):
                            # An unapplied synthetic default start (_q_had_app_m == False)
                            # is superseded ONLY for rows where an explicit prior filing's
                            # budget span overlaps this synthetic budget (e.g. Aug default
                            # overlapping an explicit Sep filing); non-overlapping earlier
                            # default budgets (e.g. Jul-Dec before a failed Feb filing)
                            # still replay and consume bills they authorized.
                            _q_span_end = _q_p.offset(_q_len, "month")
                            _q_superseded = np.zeros(person.count, dtype=bool)
                            for _es_st, _es_end, _es_m in _exp_prior_spans:
                                if (
                                    _q_p.start < _es_end.start
                                    and _es_st.start < _q_span_end.start
                                ):
                                    _q_superseded |= _es_m
                            _q_row_m = _q_row_m & ((~_q_superseded) | _q_had_app_m)
                            if np.any(_q_row_m):
                                _q_end_p = _q_p.offset(_q_len, "month")
                                # A prior budget could only have been authorized
                                # for MNO-MA if resources and home equity also
                                # qualified (at _q_p for non-acute starts, or at
                                # the qualifying non-acute month for acute starts).
                                _q_fin_ok = np.asarray(
                                    person(
                                        "medicaid_ltss_csra_resource_eligible", _q_p
                                    ),
                                    dtype=bool,
                                ) & np.asarray(
                                    person("medicaid_ltss_home_equity_eligible", _q_p),
                                    dtype=bool,
                                )
                                for _ap_f, _ac_m_f in _q_qual_month_for_ac.items():
                                    _ap_fin = np.asarray(
                                        person(
                                            "medicaid_ltss_csra_resource_eligible",
                                            _ap_f,
                                        ),
                                        dtype=bool,
                                    ) & np.asarray(
                                        person(
                                            "medicaid_ltss_home_equity_eligible", _ap_f
                                        ),
                                        dtype=bool,
                                    )
                                    _q_fin_ok = np.where(_ac_m_f, _ap_fin, _q_fin_ok)
                                _q_row_m = _q_row_m & _q_fin_ok
                                if not np.any(_q_row_m):
                                    continue
                                # Determine per-row prior-budget application month
                                # (62 P.S. § 441.3): honor the earliest explicit
                                # pa_medicaid_ltss_mno_application_month_offset at
                                # _q_p or at a strictly pre-period month inside
                                # [_q_p, _q_end_p) whose filing precedes the
                                # current application month (_cur_app_ord_pa) so
                                # a future filing never rewrites an already-
                                # authorized prior budget's cutoff.
                                _q_app_ord = np.full(
                                    person.count,
                                    _q_p.start.year * 12 + (_q_p.start.month - 1),
                                    dtype=np.int32,
                                )
                                _q_app_locked = np.zeros(person.count, dtype=bool)
                                for _qk_a in range(_q_len):
                                    _qm_a = _q_p.offset(_qk_a, "month")
                                    if _qm_a.start >= period.start:
                                        break
                                    _qm_short = np.asarray(
                                        person(
                                            "pa_medicaid_ltss_mno_shortened_budget_permitted",
                                            _qm_a,
                                        ),
                                        dtype=bool,
                                    )
                                    _qm_raw_len = np.clip(
                                        np.asarray(
                                            person(
                                                "pa_medicaid_ltss_mno_budget_months",
                                                _qm_a,
                                            ),
                                            dtype=np.int32,
                                        ),
                                        1,
                                        6,
                                    )
                                    _qm_blen = np.where(_qm_short, _qm_raw_len, 6)
                                    _qm_b_off = np.clip(
                                        np.asarray(
                                            person(
                                                "pa_medicaid_ltss_mno_budget_start_offset",
                                                _qm_a,
                                            ),
                                            dtype=np.int32,
                                        ),
                                        0,
                                        np.maximum(_qm_blen - 1, 0),
                                    )
                                    _qm_a_off = np.asarray(
                                        person(
                                            "pa_medicaid_ltss_mno_application_month_offset",
                                            _qm_a,
                                        ),
                                        dtype=np.int32,
                                    )
                                    if np.any(_qm_a_off >= 0):
                                        for _qav in sorted(
                                            {int(v) for v in _qm_a_off[_qm_a_off >= 0]}
                                        ):
                                            _qap = _qm_a.offset(-_qav, "month")
                                            _qam = int(
                                                parameters(
                                                    _qap
                                                ).gov.hhs.medicaid.eligibility.long_term_care.financial.pa.medically_needy.retroactive_coverage_months
                                            )
                                            _qm_b_off = np.where(
                                                _qm_a_off == _qav,
                                                np.minimum(_qm_b_off, _qav + _qam),
                                                _qm_b_off,
                                            )
                                    _qm_ord = _qm_a.start.year * 12 + (
                                        _qm_a.start.month - 1
                                    )
                                    _qm_filing_ord = _qm_ord - _qm_a_off
                                    _has_retro_a = (
                                        _q_row_m
                                        & (_qm_b_off == _qk_a)
                                        & (_qm_a_off >= 0)
                                        & (_qm_filing_ord < _cur_app_ord_pa)
                                    )
                                    if np.any(_has_retro_a):
                                        _q_app_ord = np.where(
                                            _has_retro_a,
                                            np.where(
                                                _q_app_locked,
                                                np.minimum(_q_app_ord, _qm_filing_ord),
                                                _qm_filing_ord,
                                            ),
                                            _q_app_ord,
                                        )
                                        _q_app_locked = _q_app_locked | _has_retro_a
                                # Compute monotonic pre-window and in-window
                                # discharge state identically to the main PA
                                # calculation so discharged prior budgets never
                                # project care after discharge.
                                _q_discharged = np.zeros(person.count, dtype=bool)
                                _q_prev_m_set = set()
                                for _pp_q in pa_set_input_periods:
                                    if _pp_q.start >= _q_p.start:
                                        continue
                                    if _pp_q.unit == MONTH and _pp_q.size == 1:
                                        _q_prev_m_set.add(_pp_q)
                                    else:
                                        _pm_q = _pp_q.first_month
                                        _pm_q_end = _pp_q.last_month
                                        while (
                                            _pm_q.start <= _pm_q_end.start
                                            and _pm_q.start < _q_p.start
                                        ):
                                            _q_prev_m_set.add(_pm_q)
                                            _pm_q = _pm_q.offset(1, "month")
                                for _prev_qp in sorted(
                                    _q_prev_m_set, key=lambda _p: _p.start
                                ):
                                    _pq_set = _pa_setting_at(_prev_qp)
                                    _pq_ac = _pa_is_acute_at(_prev_qp)
                                    _pq_ref = pa_set_has_decl or (
                                        pa_set_var is not None
                                        and pa_set_var.get_formula(_prev_qp) is not None
                                    )
                                    if _pq_ref:
                                        _pq_exp = np.ones(person.count, dtype=bool)
                                    else:
                                        _pq_exp = np.zeros(person.count, dtype=bool)
                                        for _pp_q in pa_set_input_periods:
                                            if _pp_q.contains(_prev_qp):
                                                _pq_exp = (
                                                    _pq_exp
                                                    | _pa_row_explicit_for_period(
                                                        "medicaid_ltss_setting",
                                                        pa_set_h,
                                                        _pp_q,
                                                    )
                                                )
                                    _pq_na_inst = (
                                        (
                                            _pq_set
                                            == _pq_set.possible_values.INSTITUTIONAL
                                        )
                                        & (~_pq_ac)
                                        & (_pq_exp | (~_q_discharged))
                                    )
                                    _pq_disc = (
                                        _pq_set == _pq_set.possible_values.HCBS
                                    ) | (_pq_set == _pq_set.possible_values.NONE)
                                    _q_discharged = np.where(
                                        _pq_na_inst, False, _q_discharged | _pq_disc
                                    )
                                _q_ci_total = np.zeros(person.count, dtype=np.float64)
                                _q_coc_total = np.zeros(person.count, dtype=np.float64)
                                _q_overlap_exp = np.zeros(
                                    person.count, dtype=np.float64
                                )
                                for _qk in range(_q_len):
                                    _qm_p = _q_p.offset(_qk, "month")
                                    _qm_ci, _qm_exp, _qm_coc = _abd_mn_month_balance(
                                        _qm_p,
                                        in_budget_mask=_q_row_m,
                                        budget_start_period=_q_p,
                                    )
                                    _qm_set = _pa_setting_at(_qm_p)
                                    _qm_ac = _pa_is_acute_at(_qm_p)
                                    _qm_ref = pa_set_has_decl or (
                                        pa_set_var is not None
                                        and pa_set_var.get_formula(_qm_p) is not None
                                    )
                                    if _qm_ref:
                                        _qm_set_exp = np.ones(person.count, dtype=bool)
                                    else:
                                        _qm_set_exp = np.zeros(person.count, dtype=bool)
                                        for _pp_q in pa_set_input_periods:
                                            if _pp_q.contains(_qm_p):
                                                _qm_set_exp = (
                                                    _qm_set_exp
                                                    | _pa_row_explicit_for_period(
                                                        "medicaid_ltss_setting",
                                                        pa_set_h,
                                                        _pp_q,
                                                    )
                                                )
                                    _qm_na_inst = (
                                        (
                                            _qm_set
                                            == _qm_set.possible_values.INSTITUTIONAL
                                        )
                                        & (~_qm_ac)
                                        & (_qm_set_exp | (~_q_discharged))
                                    )
                                    _qm_disc = (
                                        _qm_set == _qm_set.possible_values.HCBS
                                    ) | (_qm_set == _qm_set.possible_values.NONE)
                                    _q_discharged = np.where(
                                        _qm_na_inst, False, _q_discharged | _qm_disc
                                    )
                                    _qm_coc_eff = np.where(
                                        _qm_ac | _q_discharged, 0.0, _qm_coc
                                    )
                                    _q_ci_total = _q_ci_total + _qm_ci
                                    _q_coc_total = _q_coc_total + _qm_coc_eff
                                _q_lim = 0.0
                                for _qk6 in range(6):
                                    _q_lim += float(
                                        parameters(
                                            _q_p.offset(_qk6, "month")
                                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.pa.medically_needy.income_level
                                    )
                                # Under 62 P.S. § 441.3 and 55 Pa. Code
                                # § 181.14(d)-(e), allocate eligible incurred
                                # deductions (both pre-budget and overlapping
                                # in-window) in strict regulatory priority:
                                #   1. Health insurance premiums (§ 181.14(e)(1))
                                #   2. Non-covered medical services (§ 181.14(e)(4))
                                #   3. Covered medical services (§ 181.14(e)(5)-(6))
                                #   4. Projected institutional care (§ 181.14(e)(7))
                                _q_cut_ord = _q_app_ord - 3
                                _q_end_ord = _q_end_p.start.year * 12 + (
                                    _q_end_p.start.month - 1
                                )
                                _q_elig_prem = []
                                _q_elig_nc = []
                                _q_elig_incurred = []
                                _q_tot_incurred = np.zeros(
                                    person.count, dtype=np.float64
                                )
                                for _pi_idx, (_pp_p, _) in enumerate(
                                    _pre_prem_candidates
                                ):
                                    _pp_ord = _pp_p.start.year * 12 + (
                                        _pp_p.start.month - 1
                                    )
                                    if _pp_ord >= _q_end_ord:
                                        continue
                                    _in_cut_p = _q_row_m & (_pp_ord >= _q_cut_ord)
                                    if np.any(_in_cut_p):
                                        _q_elig_prem.append(
                                            (
                                                _pp_ord,
                                                _pre_prem_rem,
                                                _pi_idx,
                                                _in_cut_p,
                                            )
                                        )
                                        _q_tot_incurred = _q_tot_incurred + np.where(
                                            _in_cut_p, _pre_prem_rem[_pi_idx], 0.0
                                        )
                                for _wi_idx, (_wp_p, _) in enumerate(_win_prem_list):
                                    _wp_ord = _wp_p.start.year * 12 + (
                                        _wp_p.start.month - 1
                                    )
                                    if _wp_ord >= _q_end_ord:
                                        continue
                                    _in_cut_wp = _q_row_m & (_wp_ord >= _q_cut_ord)
                                    if np.any(_in_cut_wp) and np.any(
                                        _win_prem_rem[_wi_idx] > 0.0
                                    ):
                                        _q_elig_prem.append(
                                            (
                                                _wp_ord,
                                                _win_prem_rem,
                                                _wi_idx,
                                                _in_cut_wp,
                                            )
                                        )
                                        _q_tot_incurred = _q_tot_incurred + np.where(
                                            _in_cut_wp, _win_prem_rem[_wi_idx], 0.0
                                        )
                                for _ni_idx, (_np_p, _) in enumerate(
                                    _pre_noncov_candidates
                                ):
                                    _np_ord = _np_p.start.year * 12 + (
                                        _np_p.start.month - 1
                                    )
                                    if _np_ord >= _q_end_ord:
                                        continue
                                    _in_cut_n = _q_row_m & (_np_ord >= _q_cut_ord)
                                    if np.any(_in_cut_n):
                                        _q_elig_nc.append(
                                            (_np_ord, _pre_nc_rem, _ni_idx, _in_cut_n)
                                        )
                                        _q_tot_incurred = _q_tot_incurred + np.where(
                                            _in_cut_n, _pre_nc_rem[_ni_idx], 0.0
                                        )
                                for _wn_idx, (_wnp_p, _) in enumerate(_win_noncov_list):
                                    _wnp_ord = _wnp_p.start.year * 12 + (
                                        _wnp_p.start.month - 1
                                    )
                                    if _wnp_ord >= _q_end_ord:
                                        continue
                                    _in_cut_wn = _q_row_m & (_wnp_ord >= _q_cut_ord)
                                    if np.any(_in_cut_wn) and np.any(
                                        _win_nc_rem[_wn_idx] > 0.0
                                    ):
                                        _q_elig_nc.append(
                                            (_wnp_ord, _win_nc_rem, _wn_idx, _in_cut_wn)
                                        )
                                        _q_tot_incurred = _q_tot_incurred + np.where(
                                            _in_cut_wn, _win_nc_rem[_wn_idx], 0.0
                                        )
                                for _ci_idx, (_cp_p, _) in enumerate(_pre_candidates):
                                    _cp_ord = _cp_p.start.year * 12 + (
                                        _cp_p.start.month - 1
                                    )
                                    if _cp_ord >= _q_end_ord:
                                        continue
                                    _in_cut_i = _q_row_m & (_cp_ord >= _q_cut_ord)
                                    if np.any(_in_cut_i):
                                        _q_elig_incurred.append(
                                            (_cp_ord, _pre_rem, _ci_idx, _in_cut_i)
                                        )
                                        _q_tot_incurred = _q_tot_incurred + np.where(
                                            _in_cut_i, _pre_rem[_ci_idx], 0.0
                                        )
                                for _we_idx, (_wep_p, _) in enumerate(_win_exp_list):
                                    _wep_ord = _wep_p.start.year * 12 + (
                                        _wep_p.start.month - 1
                                    )
                                    if _wep_ord >= _q_end_ord:
                                        continue
                                    _in_cut_we = _q_row_m & (_wep_ord >= _q_cut_ord)
                                    if np.any(_in_cut_we) and np.any(
                                        _win_exp_rem[_we_idx] > 0.0
                                    ):
                                        _q_elig_incurred.append(
                                            (
                                                _wep_ord,
                                                _win_exp_rem,
                                                _we_idx,
                                                _in_cut_we,
                                            )
                                        )
                                        _q_tot_incurred = _q_tot_incurred + np.where(
                                            _in_cut_we, _win_exp_rem[_we_idx], 0.0
                                        )
                                # Batch 8 R49 P2 #2: Include expenses from any
                                # month in the replayed prior budget's own
                                # pre-budget or in-window history that falls
                                # outside the current budget's tracked lists
                                # (e.g. a January bill in an Aug-Jan budget
                                # replayed during a Jul-Dec Oct filing).
                                _q_hist_months = [
                                    _q_p.offset(-_qo, "month")
                                    for _qo in range(3, 0, -1)
                                ] + [_q_p.offset(_qk, "month") for _qk in range(_q_len)]
                                for _xh_p in _q_hist_months:
                                    _xh_ord = _xh_p.start.year * 12 + (
                                        _xh_p.start.month - 1
                                    )
                                    if _xh_ord >= _q_end_ord:
                                        continue
                                    _in_cut_xh = _q_row_m & (_xh_ord >= _q_cut_ord)
                                    if not np.any(_in_cut_xh):
                                        continue
                                    if _xh_p not in _tracked_prem_ps:
                                        if _xh_p not in _ext_prem_rem_map:
                                            _ext_prem_rem_map[_xh_p] = _recover_cents(
                                                max_(
                                                    person(
                                                        "pa_medicaid_ltss_mno_health_insurance_premiums",
                                                        _xh_p,
                                                    ),
                                                    0,
                                                )
                                            )
                                        if np.any(_ext_prem_rem_map[_xh_p] > 0.0):
                                            _q_elig_prem.append(
                                                (
                                                    _xh_ord,
                                                    _ext_prem_rem_map,
                                                    _xh_p,
                                                    _in_cut_xh,
                                                )
                                            )
                                            _q_tot_incurred = (
                                                _q_tot_incurred
                                                + np.where(
                                                    _in_cut_xh,
                                                    _ext_prem_rem_map[_xh_p],
                                                    0.0,
                                                )
                                            )
                                    if _xh_p not in _tracked_nc_ps:
                                        if _xh_p not in _ext_nc_rem_map:
                                            _ext_nc_rem_map[_xh_p] = _recover_cents(
                                                max_(
                                                    person(
                                                        "pa_medicaid_ltss_mno_noncovered_medical_expenses",
                                                        _xh_p,
                                                    ),
                                                    0,
                                                )
                                            )
                                        if np.any(_ext_nc_rem_map[_xh_p] > 0.0):
                                            _q_elig_nc.append(
                                                (
                                                    _xh_ord,
                                                    _ext_nc_rem_map,
                                                    _xh_p,
                                                    _in_cut_xh,
                                                )
                                            )
                                            _q_tot_incurred = (
                                                _q_tot_incurred
                                                + np.where(
                                                    _in_cut_xh,
                                                    _ext_nc_rem_map[_xh_p],
                                                    0.0,
                                                )
                                            )
                                    if _xh_p not in _tracked_exp_ps:
                                        if _xh_p not in _ext_exp_rem_map:
                                            _xh_exp_is_ref = (
                                                pa_tbs is not None
                                                and _is_var_reformed(
                                                    pa_tbs,
                                                    "medicaid_ltss_medically_needy_expenses",
                                                    period_obj=_xh_p,
                                                )
                                            )
                                            if _xh_exp_is_ref:
                                                _xh_exp_m = np.ones(
                                                    person.count, dtype=bool
                                                )
                                            elif _xh_p in _pa_exp_in_ps:
                                                _xh_exp_m = _pa_row_explicit_for_period(
                                                    "medicaid_ltss_medically_needy_expenses",
                                                    _pa_exp_h,
                                                    _xh_p,
                                                )
                                            elif any(
                                                _ep.contains(_xh_p)
                                                for _ep in _pa_exp_in_ps
                                            ):
                                                _xh_exp_m = np.ones(
                                                    person.count, dtype=bool
                                                )
                                            else:
                                                _xh_exp_m = np.zeros(
                                                    person.count, dtype=bool
                                                )
                                            _xh_raw_v, _xh_raw_r = (
                                                _b8_eval_reformed_for_non_direct(
                                                    person,
                                                    _xh_p,
                                                    "medicaid_ltss_medically_needy_expenses",
                                                    person(
                                                        "medicaid_ltss_medically_needy_expenses",
                                                        _xh_p,
                                                    ),
                                                    person(
                                                        "medicaid_ltss_medically_needy_expenses_precision_residual",
                                                        _xh_p,
                                                    ),
                                                    branch_name=branch_name,
                                                )
                                            )
                                            _ext_exp_rem_map[_xh_p] = np.where(
                                                _xh_exp_m,
                                                _with_residual64(
                                                    np.maximum(_xh_raw_v, 0.0),
                                                    _xh_raw_r,
                                                ),
                                                0.0,
                                            )
                                        if np.any(_ext_exp_rem_map[_xh_p] > 0.0):
                                            _q_elig_incurred.append(
                                                (
                                                    _xh_ord,
                                                    _ext_exp_rem_map,
                                                    _xh_p,
                                                    _in_cut_xh,
                                                )
                                            )
                                            _q_tot_incurred = (
                                                _q_tot_incurred
                                                + np.where(
                                                    _in_cut_xh,
                                                    _ext_exp_rem_map[_xh_p],
                                                    0.0,
                                                )
                                            )
                                _q_elig_prem.sort(key=lambda _t: _t[0])
                                _q_elig_nc.sort(key=lambda _t: _t[0])
                                _q_elig_incurred.sort(key=lambda _t: _t[0])
                                _q_qual = _q_row_m & (
                                    np.round(
                                        np.maximum(
                                            _q_ci_total
                                            - _q_tot_incurred
                                            - _q_coc_total,
                                            0.0,
                                        ),
                                        6,
                                    )
                                    <= np.round(_q_lim, 6)
                                )
                                if np.any(_q_qual) and (
                                    _q_elig_prem or _q_elig_nc or _q_elig_incurred
                                ):
                                    _q_rem_need = np.where(
                                        _q_qual,
                                        np.maximum(_q_ci_total - _q_lim, 0.0),
                                        0.0,
                                    )
                                    # Priority 1: § 181.14(e)(1) health insurance premiums
                                    for _, _rem_lst, _b_idx, _in_cut_b in _q_elig_prem:
                                        _use_mask_b = _q_qual & _in_cut_b
                                        _used_b = np.where(
                                            _use_mask_b,
                                            np.minimum(_rem_lst[_b_idx], _q_rem_need),
                                            0.0,
                                        )
                                        _rem_lst[_b_idx] = _rem_lst[_b_idx] - _used_b
                                        _q_rem_need = np.maximum(
                                            _q_rem_need - _used_b, 0.0
                                        )
                                    # Priority 2: § 181.14(e)(4) non-covered medical services
                                    for _, _rem_lst, _b_idx, _in_cut_b in _q_elig_nc:
                                        _use_mask_b = _q_qual & _in_cut_b
                                        _used_b = np.where(
                                            _use_mask_b,
                                            np.minimum(_rem_lst[_b_idx], _q_rem_need),
                                            0.0,
                                        )
                                        _rem_lst[_b_idx] = _rem_lst[_b_idx] - _used_b
                                        _q_rem_need = np.maximum(
                                            _q_rem_need - _used_b, 0.0
                                        )
                                    # Priority 3: § 181.14(e)(5)-(6) covered medical services
                                    for (
                                        _,
                                        _rem_lst,
                                        _b_idx,
                                        _in_cut_b,
                                    ) in _q_elig_incurred:
                                        _use_mask_b = _q_qual & _in_cut_b
                                        _used_b = np.where(
                                            _use_mask_b,
                                            np.minimum(_rem_lst[_b_idx], _q_rem_need),
                                            0.0,
                                        )
                                        _rem_lst[_b_idx] = _rem_lst[_b_idx] - _used_b
                                        _q_rem_need = np.maximum(
                                            _q_rem_need - _used_b, 0.0
                                        )
                        # Restore any in-window deductions already consumed by
                        # an overlapping prior budget (preventing double-deduction
                        # under 55 Pa. Code § 181.14(d)(1)(iv)).
                        for _wk_i in range(len(_win_prem_list)):
                            win_bal = (
                                win_bal
                                + (_win_prem_list[_wk_i][1] - _win_prem_rem[_wk_i])
                                + (_win_noncov_list[_wk_i][1] - _win_nc_rem[_wk_i])
                                + (_win_exp_list[_wk_i][1] - _win_exp_rem[_wk_i])
                            )
                        # Apply each remaining pre-budget premium, noncovered
                        # service, and covered bill only to rows whose 3-month
                        # pre-application cutoff (62 P.S. § 441.3) includes it.
                        for _pi_idx, (_pp_p, _) in enumerate(_pre_prem_candidates):
                            _row_in_cut_p = np.zeros(person.count, dtype=bool)
                            for _ao in _app_off_vals:
                                _cut_ao = period.offset(-(_ao + 3), "month")
                                if _pp_p.start >= _cut_ao.start:
                                    _row_in_cut_p = _row_in_cut_p | (
                                        _eff_app_off == _ao
                                    )
                            win_bal = win_bal - np.where(
                                _row_in_cut_p, _pre_prem_rem[_pi_idx], 0.0
                            )
                        for _ni_idx, (_np_p, _) in enumerate(_pre_noncov_candidates):
                            _row_in_cut_n = np.zeros(person.count, dtype=bool)
                            for _ao in _app_off_vals:
                                _cut_ao = period.offset(-(_ao + 3), "month")
                                if _np_p.start >= _cut_ao.start:
                                    _row_in_cut_n = _row_in_cut_n | (
                                        _eff_app_off == _ao
                                    )
                            win_bal = win_bal - np.where(
                                _row_in_cut_n, _pre_nc_rem[_ni_idx], 0.0
                            )
                        for _ci_idx, (_cp_p, _) in enumerate(_pre_candidates):
                            _row_in_cutoff = np.zeros(person.count, dtype=bool)
                            for _ao in _app_off_vals:
                                _cut_ao = period.offset(-(_ao + 3), "month")
                                if _cp_p.start >= _cut_ao.start:
                                    _row_in_cutoff = _row_in_cutoff | (
                                        _eff_app_off == _ao
                                    )
                            win_bal = win_bal - np.where(
                                _row_in_cutoff, _pre_rem[_ci_idx], 0.0
                            )
                # 55 Pa. Code § 181.1(b) & § 181.12(c): even when a deceased
                # applicant's retroactive MNO income period is shortened below
                # 6 months, the full 6-month MNIL ($2,550 per CMS-approved State
                # Plan TN No. 90-01) still applies without proration.
                win_lim = 0.0
                for k in range(6):
                    rel = k - start_off
                    if rel not in limit_cache:
                        m_period = period.offset(rel, "month")
                        limit_cache[rel] = float(
                            parameters(
                                m_period
                            ).gov.hhs.medicaid.eligibility.long_term_care.financial.pa.medically_needy.income_level
                        )
                    win_lim += limit_cache[rel]
                pa_budget_balance = np.where(win_mask, win_bal, pa_budget_balance)
                pa_budget_limit = np.where(win_mask, win_lim, pa_budget_limit)
            pa_institutional_mn_eligible = pa_mn_active & (
                np.round(np.maximum(pa_budget_balance, 0.0), 6)
                <= np.round(pa_budget_limit, 6)
            )
        else:
            pa_institutional_mn_eligible = np.zeros_like(
                va_institutional_mn_eligible, dtype=bool
            )

        b9_any_state = (
            (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
            | (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.NC)
            | (state == states.KS)
            | (state == states.NE)
            | (state == states.UT)
            | (state == states.MT)
            | (state == states.ND)
            | (state == states.MA)
            | (state == states.MN)
            | (state == states.MO)
            | (state == states.CT)
            | (state == states.IL)
            | (state == states.ME)
            | (state == states.NH)
            | (state == states.VT)
            | (state == states.HI)
            | (state == states.CA)
            | (state == states.NY)
            | (state == states.DC)
        )
        mi_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        wi_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        ri_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        la_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        wv_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        md_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        nc_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        ks_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        ne_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        ut_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        mt_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        nd_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        ma_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        mn_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        mo_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        ct_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        il_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        me_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        nh_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        vt_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        hi_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        ca_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        ny_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        dc_institutional_mn_eligible = np.zeros_like(b9_any_state, dtype=bool)
        dc_special_income_couple_override_mask = np.zeros_like(b9_any_state, dtype=bool)
        dc_special_income_couple_ok = np.zeros_like(b9_any_state, dtype=bool)
        ri_ssi_income_exempt = np.zeros_like(b9_any_state, dtype=bool)
        dc_ssi_income_exempt = np.zeros_like(b9_any_state, dtype=bool)
        if np.any(b9_any_state):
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

            def _abd_mn_month_balance_b9(
                target_period,
                apply_general_disregard=True,
                in_budget_mask=None,
                budget_start_period=None,
                return_components=False,
                return_md_components=False,
                return_b11_details=False,
            ):
                ssi_ex = parameters(target_period).gov.ssa.ssi.income.exclusions
                st_t = person.household("state_code", target_period)
                st_vals = st_t.possible_values
                rep_e = person(
                    "medicaid_ltss_reported_gross_earned_income", target_period
                )
                ge_eff64, ge_is_reformed = (
                    compute_medicaid_ltss_gross_earned_effective64(
                        person, target_period, parameters, branch_name=branch_name
                    )
                )
                ge_ov_on = (
                    person("medicaid_ltss_gross_earned_income_override", target_period)
                    >= 0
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
                rep_u = person(
                    "medicaid_ltss_reported_gross_unearned_income", target_period
                )
                gu_ov_on = (
                    person(
                        "medicaid_ltss_gross_unearned_income_override", target_period
                    )
                    >= 0
                ) | person(
                    "medicaid_ltss_gross_unearned_income_explicit_marker", target_period
                )
                rep_u_res = np.where(
                    gu_ov_on,
                    person(
                        "medicaid_ltss_gross_unearned_income_precision_residual",
                        target_period,
                    ),
                    person(
                        "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                        target_period,
                    ),
                )
                qit_e = person(
                    "medicaid_ltss_qit_adjusted_earned_income", target_period
                )
                qit_u = person(
                    "medicaid_ltss_qit_adjusted_unearned_income", target_period
                )
                # In VA, PA, MI, WI, and RI (no QIT), preserve float64 precision
                # from reported, directly supplied, or reformed gross inputs above
                # $131,072 without reapplying a lower-priority reported residual
                # onto reformed wages.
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
                qit_e_h = (
                    person.get_holder("medicaid_ltss_qit_adjusted_earned_income")
                    if getattr(person, "simulation", None) is not None
                    else None
                )
                qit_e_direct = qit_e_h is not None and target_period in (
                    set(qit_e_h.get_input_periods(branch_name=branch_name))
                    & set(qit_e_h.get_known_periods(branch_name=branch_name))
                )
                qit_u_h = (
                    person.get_holder("medicaid_ltss_qit_adjusted_unearned_income")
                    if getattr(person, "simulation", None) is not None
                    else None
                )
                qit_u_direct = qit_u_h is not None and target_period in (
                    set(qit_u_h.get_input_periods(branch_name=branch_name))
                    & set(qit_u_h.get_known_periods(branch_name=branch_name))
                )
                qit_e_reformed = False
                qit_u_reformed = False
                sim_qit_e = getattr(person, "simulation", None)
                if sim_qit_e is not None:
                    from policyengine_us.tools.ltss_mn_inputs import _is_reformed_in_tbs

                    qit_e_reformed = _is_reformed_in_tbs(
                        sim_qit_e.tax_benefit_system,
                        "medicaid_ltss_qit_adjusted_earned_income",
                        target_period,
                    )
                    qit_u_reformed = _is_reformed_in_tbs(
                        sim_qit_e.tax_benefit_system,
                        "medicaid_ltss_qit_adjusted_unearned_income",
                        target_period,
                    )
                    gu_is_reformed = _is_reformed_in_tbs(
                        sim_qit_e.tax_benefit_system,
                        "medicaid_ltss_gross_unearned_income",
                        target_period,
                    )
                else:
                    gu_is_reformed = False
                qit_e_explicit_row = np.zeros(person.count, dtype=bool)
                if qit_e_direct:
                    qe_mk_h = (
                        person.get_holder(
                            "medicaid_ltss_qit_adjusted_earned_income_sparse_explicit_marker"
                        )
                        if sim_qit_e is not None
                        and "medicaid_ltss_qit_adjusted_earned_income_sparse_explicit_marker"
                        in sim_qit_e.tax_benefit_system.variables
                        else None
                    )
                    if qe_mk_h is not None and target_period in set(
                        qe_mk_h.get_input_periods(branch_name=branch_name)
                    ):
                        qit_e_explicit_row = np.asarray(
                            person(
                                "medicaid_ltss_qit_adjusted_earned_income_sparse_explicit_marker",
                                target_period,
                            ),
                            dtype=bool,
                        )
                    else:
                        qit_e_explicit_row = np.ones(person.count, dtype=bool)
                qit_e_override_row = qit_e_explicit_row | bool(qit_e_reformed)
                qit_u_explicit_row = np.zeros(person.count, dtype=bool)
                if qit_u_direct:
                    qu_mk_h = (
                        person.get_holder(
                            "medicaid_ltss_qit_adjusted_unearned_income_sparse_explicit_marker"
                        )
                        if sim_qit_e is not None
                        and "medicaid_ltss_qit_adjusted_unearned_income_sparse_explicit_marker"
                        in sim_qit_e.tax_benefit_system.variables
                        else None
                    )
                    if qu_mk_h is not None and target_period in set(
                        qu_mk_h.get_input_periods(branch_name=branch_name)
                    ):
                        qit_u_explicit_row = np.asarray(
                            person(
                                "medicaid_ltss_qit_adjusted_unearned_income_sparse_explicit_marker",
                                target_period,
                            ),
                            dtype=bool,
                        )
                    else:
                        qit_u_explicit_row = np.ones(person.count, dtype=bool)
                qit_u_override_row = qit_u_explicit_row | bool(qit_u_reformed)
                qit_e_dir_res = person(
                    "medicaid_ltss_qit_adjusted_earned_income_precision_residual",
                    target_period,
                )
                qit_u_dir_res = person(
                    "medicaid_ltss_qit_adjusted_unearned_income_precision_residual",
                    target_period,
                )
                eff_e_res_b10 = np.where(
                    qit_e_explicit_row,
                    qit_e_dir_res,
                    np.where(ge_is_reformed | qit_e_reformed, 0.0, rep_e_res),
                )
                gu_h = (
                    person.get_holder("medicaid_ltss_gross_unearned_income")
                    if sim_qit_e is not None
                    else None
                )
                gu_direct_in = gu_h is not None and target_period in (
                    set(gu_h.get_input_periods(branch_name=branch_name))
                    & set(gu_h.get_known_periods(branch_name=branch_name))
                )
                eff_u_res_b10 = np.where(
                    qit_u_explicit_row,
                    qit_u_dir_res,
                    np.where(
                        qit_u_reformed,
                        0.0,
                        np.where(
                            gu_is_reformed,
                            np.where(
                                gu_direct_in,
                                person(
                                    "medicaid_ltss_gross_unearned_income_precision_residual",
                                    target_period,
                                ),
                                0.0,
                            ),
                            rep_u_res,
                        ),
                    ),
                )
                mn_earned = np.where(
                    mn_no_qit_state & ge_is_reformed & (~qit_e_override_row),
                    np.maximum(ge_eff64, 0.0),
                    np.where(
                        (qit_e_explicit_row | mn_no_qit_state) & (eff_e_res_b10 != 0),
                        np.maximum(_with_residual64(qit_e, eff_e_res_b10), 0.0),
                        _recover_cents(max_(qit_e, 0)),
                    ),
                )
                mn_unearned_gross = np.where(
                    mn_no_qit_state & (eff_u_res_b10 != 0),
                    np.maximum(_with_residual64(qit_u, eff_u_res_b10), 0.0),
                    _recover_cents(max_(qit_u, 0)),
                )
                mn_va_aa = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_va_aid_and_attendance_income", target_period
                        ),
                        0,
                    )
                )
                mn_fed_non_inc_raw = max_(
                    person("medicaid_ltss_excluded_non_income", target_period), 0
                )
                mn_fed_non_inc_res = person(
                    "medicaid_ltss_excluded_non_income_precision_residual",
                    target_period,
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
                            person(
                                "ri_medicaid_ltss_reduced_va_pension", target_period
                            ),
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
                # 42 U.S.C. § 1382a(b)(3) & (23), 20 C.F.R. § 416.1124(c)(22),
                # SPA LA-23-0002 p. 56, LA-23-0028 p. 40, WV IMM § 24.7.2.D, WV-25-0003 p. 94:
                # LA and WV SSI-method medically needy determinations also exclude
                # countable-resource interest/dividends and $60/$30 quarterly irregular income.
                # Candidate: us-la:medicaid-ltss-burial-fund-interest
                b9_ssi_excl_mask = (
                    (st_t == st_vals.MI)
                    | (st_t == st_vals.WI)
                    | (st_t == st_vals.RI)
                    | (st_t == st_vals.LA)
                    | (st_t == st_vals.WV)
                    | (st_t == st_vals.NC)
                    | (st_t == st_vals.KS)
                    | (st_t == st_vals.NE)
                    | (st_t == st_vals.UT)
                    | (st_t == st_vals.MT)
                    | (st_t == st_vals.ND)
                    | (st_t == st_vals.DC)
                )
                b9_ssi_infreq_mask = (b9_ssi_excl_mask & (st_t != st_vals.ND)) | (
                    st_t == st_vals.NH
                )
                if np.any(b9_ssi_excl_mask | (st_t == st_vals.NH)):

                    def _mn_b9_int_div_at(mp):
                        raw_int = _recover_cents(
                            max_(person("medicaid_ltss_interest_income", mp), 0)
                        )
                        raw_div = _recover_cents(
                            max_(person("medicaid_ltss_dividend_income", mp), 0)
                        )
                        raw_id = raw_int + raw_div
                        countable_id = _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_countable_interest_and_dividend_income",
                                    mp,
                                ),
                                0,
                            )
                        )
                        base_excl = np.maximum(raw_id - countable_id, 0.0)
                        rem_c_total = np.minimum(raw_id, countable_id)
                        # K.A.R. 129-6-113(r), Approved SPA KS-25-0019 p. 46, and
                        # KDHE KEESM § 6410: interest and dividend income not
                        # exceeding $50/month is exempt in KS Stage 1 medically
                        # needy budgeting (if > $50/month, the full otherwise-
                        # countable amount is counted).
                        ks_extra = np.where(
                            (st_t == st_vals.KS) & (np.round(rem_c_total, 6) <= 50.0),
                            rem_c_total,
                            0.0,
                        )
                        # 477 Neb. Admin. Code ch. 22 §§ 005.02(F) & 005.02(M):
                        # otherwise-countable interest and dividends each receive a
                        # $10/month per-source disregard in Nebraska ABD budgeting.
                        # Without a source-level split of countable_id between
                        # interest and dividends, take the guaranteed minimum across
                        # feasible splits (concave endpoints) so a single countable
                        # source cannot claim two $10 disregards when the other type
                        # is exempt.
                        _ne_c_int_lo = np.maximum(rem_c_total - raw_div, 0.0)
                        _ne_c_div_hi = np.maximum(rem_c_total - _ne_c_int_lo, 0.0)
                        _ne_c_int_hi = np.minimum(raw_int, rem_c_total)
                        _ne_c_div_lo = np.maximum(rem_c_total - _ne_c_int_hi, 0.0)
                        _ne_sim = getattr(person, "simulation", None)
                        _ne_gambling_mo = (
                            _recover_cents(
                                max_(person("gambling_winnings", mp.this_year), 0)
                            )
                            / float(MONTHS_IN_YEAR)
                            if (
                                _ne_sim is not None
                                and "gambling_winnings"
                                in _ne_sim.tax_benefit_system.variables
                            )
                            else np.zeros(person.count, dtype=np.float64)
                        )
                        _ne_rep_u_mp = _recover_cents(
                            person("medicaid_ltss_reported_gross_unearned_income", mp)
                        )
                        _ne_gambling_auto = np.where(
                            _ne_rep_u_mp >= 0.0,
                            np.minimum(np.minimum(_ne_gambling_mo, 10.0), _ne_rep_u_mp),
                            0.0,
                        )
                        _ne_disregard_guaranteed = (
                            np.minimum(
                                np.minimum(_ne_c_int_lo, 10.0)
                                + np.minimum(_ne_c_div_hi, 10.0),
                                np.minimum(_ne_c_int_hi, 10.0)
                                + np.minimum(_ne_c_div_lo, 10.0),
                            )
                            + _ne_gambling_auto
                        )
                        _ne_per_src_in = _recover_cents(
                            max_(
                                person(
                                    "ne_medicaid_ltss_interest_dividend_per_source_disregard",
                                    mp,
                                ),
                                0,
                            )
                        )
                        _ne_disregard_eff = np.maximum(
                            _ne_disregard_guaranteed,
                            _ne_per_src_in,
                        )
                        ne_extra = np.where(
                            st_t == st_vals.NE,
                            _ne_disregard_eff,
                            0.0,
                        )
                        return base_excl + ks_extra + ne_extra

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
                                        person(
                                            "ri_medicaid_ltss_reduced_va_pension", mp
                                        ),
                                        0,
                                    )
                                ),
                                0.0,
                            )
                            + np.where(
                                st_t == st_vals.MI,
                                _recover_cents(
                                    max_(
                                        person(
                                            "mi_medicaid_ltss_excluded_fip_and_rca", mp
                                        ),
                                        0,
                                    )
                                ),
                                0.0,
                            )
                            + np.where(
                                (st_t == st_vals.LA)
                                | (st_t == st_vals.WV)
                                | (st_t == st_vals.MD),
                                np.where(
                                    np.asarray(
                                        person(
                                            "medicaid_ltss_state_local_needs_based_assistance_explicit_marker",
                                            mp,
                                        ),
                                        dtype=bool,
                                    )
                                    | _has_active_calculation(
                                        "medicaid_ltss_state_local_needs_based_assistance",
                                        mp,
                                    ),
                                    _recover_cents(
                                        max_(
                                            person(
                                                "medicaid_ltss_state_local_needs_based_assistance",
                                                mp,
                                            ),
                                            0,
                                        )
                                    ),
                                    0.0,
                                ),
                                _recover_cents(
                                    max_(
                                        person(
                                            "medicaid_ltss_state_local_needs_based_assistance",
                                            mp,
                                        ),
                                        0,
                                    )
                                ),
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
                    mn_b9_int_div = np.where(b9_ssi_excl_mask, b9_cur_int_div, 0.0)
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

                    def _wv_net_infreq_e_at(mp, raw_ie, e_gross):
                        if not np.any(st_t == st_vals.WV):
                            return raw_ie
                        wv_c = np.where(
                            st_t == st_vals.WV,
                            _recover_cents(
                                max_(
                                    person("wv_medicaid_ltss_census_bureau_wages", mp),
                                    0,
                                )
                            ),
                            0.0,
                        )
                        wv_c_eff = np.minimum(wv_c, e_gross)
                        wv_ovl_raw = _recover_cents(
                            person(
                                "wv_medicaid_ltss_infrequent_earned_overlapping_census_wages",
                                mp,
                            )
                        )
                        wv_ovl = np.where(
                            wv_ovl_raw >= 0.0,
                            np.minimum(wv_ovl_raw, wv_c_eff),
                            wv_c_eff,
                        )
                        wv_e_rem = np.maximum(e_gross - wv_c_eff, 0.0)
                        wv_net_ie = np.minimum(
                            np.maximum(raw_ie - np.minimum(raw_ie, wv_ovl), 0.0),
                            wv_e_rem,
                        )
                        return np.where(st_t == st_vals.WV, wv_net_ie, raw_ie)

                    for qm in range(q_start_m, target_period.start.month):
                        qp = target_period.offset(
                            qm - target_period.start.month, "month"
                        )
                        qp_ex = parameters(qp).gov.ssa.ssi.income.exclusions
                        qp_u_cap = float(
                            qp_ex.infrequent_or_irregular.unearned_quarterly_cap
                        )
                        qp_e_cap = float(
                            qp_ex.infrequent_or_irregular.earned_quarterly_cap
                        )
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
                        if np.any(st_t == st_vals.WV):
                            q_wv_e_gross = np.where(
                                st_t == st_vals.WV,
                                _recover_cents(
                                    max_(
                                        person(
                                            "medicaid_ltss_qit_adjusted_earned_income",
                                            qp,
                                        ),
                                        0,
                                    )
                                ),
                                0.0,
                            )
                            q_e_cand_m = _wv_net_infreq_e_at(
                                qp, q_e_cand_m, q_wv_e_gross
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
                                    np.where(b9_ssi_excl_mask, q_u_cand_m, 0.0)
                                ),
                                dtype=np.float64,
                            )
                            cq_e_cand_m = np.asarray(
                                person.marital_unit.sum(
                                    np.where(b9_ssi_excl_mask, q_e_cand_m, 0.0)
                                ),
                                dtype=np.float64,
                            )
                            cq_u_used = cq_u_used + np.minimum(
                                cq_u_cand_m, np.maximum(qp_u_cap - cq_u_used, 0.0)
                            )
                            cq_e_used = cq_e_used + np.minimum(
                                cq_e_cand_m, np.maximum(qp_e_cap - cq_e_used, 0.0)
                            )
                    cur_infreq_u_cand = np.where(
                        b9_ssi_infreq_mask,
                        _mn_b9_net_infreq_u_at(
                            target_period, b9_cur_int_div, b9_cur_non_int_other_u_excl
                        ),
                        0.0,
                    )
                    cur_infreq_e_cand = np.where(
                        b9_ssi_infreq_mask,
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
                    if np.any(st_t == st_vals.WV):
                        cur_infreq_e_cand = _wv_net_infreq_e_at(
                            target_period, cur_infreq_e_cand, mn_earned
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
                    couple_b9_infreq_u = np.zeros_like(
                        mn_unearned_gross, dtype=np.float64
                    )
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
                            "wi_medicaid_ltss_social_security_cola_disregard",
                            target_period,
                        )
                    )
                    wi_cola_auto = np.zeros_like(mn_unearned_gross, dtype=np.float64)
                    if target_period.start.month in (1, 2, 3):
                        from policyengine_core import periods as pe_periods

                        prev_dec = pe_periods.period(
                            f"{target_period.start.year - 1}-12"
                        )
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
                                person(
                                    "ca_medicaid_ltss_family_allowance", target_period
                                ),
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
                if np.any(st_t == st_vals.WV):
                    mn_wv_census_wages = np.where(
                        st_t == st_vals.WV,
                        _recover_cents(
                            max_(
                                person(
                                    "wv_medicaid_ltss_census_bureau_wages",
                                    target_period,
                                ),
                                0,
                            )
                        ),
                        0.0,
                    )
                else:
                    mn_wv_census_wages = 0.0
                mn_wv_census_eff = np.minimum(mn_wv_census_wages, mn_earned)
                mn_earned_after_census = np.maximum(mn_earned - mn_wv_census_eff, 0.0)
                mn_earned_ssi = np.maximum(mn_earned_after_census - mn_b9_infreq_e, 0.0)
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
                        _with_residual64(mn_state_local_nb_raw, mn_state_local_nb_res),
                        0.0,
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
                # mi_medicaid_ltss_excluded_fip_and_rca), WI (MEH 15.3.37), and RI
                # (210-RICR-40-00-3 § 3.4.4) exclude qualifying needs-based
                # assistance from countable unearned income; PA counts wholly
                # state/local aid in unearned income but allows the $20 general
                # disregard against it (55 Pa. Code § 181.131(b)).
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
                                    "mi_medicaid_ltss_excluded_fip_and_rca",
                                    target_period,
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
                            "medicaid_ltss_qit_adjusted_needs_based_income",
                            target_period,
                        ),
                        0,
                    )
                )
                mn_needs_based_bar = np.where(
                    excl_state_local_nb | (st_t == st_vals.PA),
                    np.maximum(
                        mn_needs_based_raw - mn_state_local_nb - mn_mi_fip_rca, 0.0
                    ),
                    mn_needs_based_raw,
                )
                general_excl = float(ssi_ex.general) if apply_general_disregard else 0.0
                mn_unearned_disregard = np.minimum(
                    np.maximum(mn_unearned - mn_needs_based_bar, 0.0),
                    general_excl,
                )
                mn_unused_general = np.maximum(
                    general_excl - mn_unearned_disregard, 0.0
                )
                # 20 CFR § 416.1112(c)(3), Approved MI State Plan MI-25-0101
                # p. 96, Approved WI State Plan WI-25-0005 p. 88, RI 210-RICR-40-00-3
                # § 3.4.3(A)(6): apply the SSI student earned-income exclusion
                # consecutively from January up to the annual cap before $20, $65,
                # IRWE, halving, and BWE.
                mn_student_excl = np.zeros_like(mn_earned_ssi, dtype=np.float64)
                couple_student_excl = np.zeros_like(mn_earned_ssi, dtype=np.float64)
                stu_state_mask = (
                    (st_t == st_vals.MI)
                    | (st_t == st_vals.WI)
                    | (st_t == st_vals.RI)
                    | (st_t == st_vals.LA)
                    | (st_t == st_vals.WV)
                    | (st_t == st_vals.MD)
                    | (st_t == st_vals.NC)
                    | (st_t == st_vals.NE)
                    | (st_t == st_vals.MN)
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
                    ft_cur = np.asarray(
                        person("is_full_time_student", tp_yr), dtype=bool
                    )
                    cur_stu_attending = np.where(reg_exp_cur, reg_cur, reg_cur | ft_cur)
                    try:
                        abd_yr_stu = np.asarray(
                            person("is_ssi_aged_blind_disabled", tp_yr), dtype=bool
                        )
                    except AttributeError:
                        abd_yr_stu = np.zeros(person.count, dtype=bool)
                    from policyengine_us.tools.ltss_mn_inputs import (
                        resolve_ssdi_monthly_amount64,
                    )

                    stu_ssdi_dis = (
                        (st_t == st_vals.RI)
                        | (st_t == st_vals.MI)
                        | (st_t == st_vals.WI)
                        | (st_t == st_vals.LA)
                        | (st_t == st_vals.WV)
                        | (st_t == st_vals.MD)
                        | (st_t == st_vals.NC)
                        | (st_t == st_vals.KS)
                        | (st_t == st_vals.NE)
                        | (st_t == st_vals.MN)
                    ) & (
                        resolve_ssdi_monthly_amount64(
                            person, target_period, branch_name=branch_name
                        )
                        > 0.0
                    )
                    stu_mn_smrt = (st_t == st_vals.MN) & np.asarray(
                        person(
                            "mn_medicaid_ltss_has_ssa_or_smrt_disability_certification",
                            target_period,
                        ),
                        dtype=bool,
                    )
                    _mn_is_ssi_dis = np.zeros(person.count, dtype=bool)
                    if np.any(st_t == st_vals.MN):
                        _mn_is_ssi_dis = (st_t == st_vals.MN) & np.asarray(
                            person("is_ssi_disabled", tp_yr), dtype=bool
                        )
                    stu_bd = (
                        person("is_blind", tp_yr)
                        | person("meets_ssi_disability_criteria", tp_yr)
                        | _mn_is_ssi_dis
                        | stu_ssdi_dis
                        | stu_mn_smrt
                        | ((person("age", tp_yr) < 65) & abd_yr_stu)
                    )
                    # SSA POMS SI 00820.510 / SI 00501.010: a student remains
                    # eligible for the Student Earned Income Exclusion through
                    # the entire calendar month in which age 22 is attained
                    # (attaining on the day before the birthday: a July 2
                    # birthday attains age 22 on July 1, so July is the
                    # attainment month and remains eligible, whereas a July 1
                    # birthday attained age 22 on June 30).
                    stu_att_month_state = (
                        (st_t == st_vals.LA)
                        | (st_t == st_vals.WV)
                        | (st_t == st_vals.MD)
                    )

                    def _stu_age_ok_at(age_arr_s, p_s):
                        age_ok_base = age_arr_s < stu_p.age_limit
                        if not np.any(stu_att_month_state):
                            return age_ok_base
                        sim_ma = getattr(person, "simulation", None)
                        ma_h_s = (
                            person.get_holder("monthly_age")
                            if sim_ma is not None
                            and "monthly_age" in sim_ma.tax_benefit_system.variables
                            else None
                        )
                        ma_in_s = ma_h_s is not None and (
                            p_s
                            in set(ma_h_s.get_input_periods(branch_name=branch_name))
                        )
                        row_has_ma_s = (
                            np.asarray(person("monthly_age", p_s), dtype=np.float64) > 0
                            if ma_in_s
                            else np.zeros(person.count, dtype=bool)
                        )
                        bm_s = np.asarray(
                            person("social_security_birth_month", p_s.this_year),
                            dtype=np.int64,
                        )
                        bd_s = np.asarray(
                            person("social_security_birth_day", p_s.this_year),
                            dtype=np.int64,
                        )
                        in_att_mo_s = (
                            (age_arr_s == stu_p.age_limit)
                            & (bm_s == p_s.start.month)
                            & (bd_s >= 2)
                        )
                        return age_ok_base | (stu_att_month_state & in_att_mo_s)

                    # Under 20 CFR §§ 416.1112(c)(3), 416.1161(a)(1) & SSA POMS
                    # SI 00820.510, in a WI ABD couple budget a non-ABD spouse
                    # under age 22 regularly attending school also receives the
                    # shared couple student earned-income exclusion.
                    if return_components:
                        wi_cal_age_cur, _ = compute_ltss_month_age(
                            person,
                            target_period,
                            branch_name=branch_name,
                            calendar_month_attainment=True,
                        )
                        wi_mu_has_abd = (st_t == st_vals.WI) & np.asarray(
                            person.marital_unit.any(stu_bd | (wi_cal_age_cur >= 65)),
                            dtype=bool,
                        )
                        stu_bd_couple = stu_bd | wi_mu_has_abd
                    else:
                        stu_bd_couple = stu_bd
                    cur_stu_age_ok = _stu_age_ok_at(cur_month_age, target_period)
                    stu_age_abd = cur_stu_age_ok & stu_bd
                    is_mn_student = stu_state_mask & cur_stu_attending & stu_age_abd
                    is_couple_student = (
                        stu_state_mask
                        & cur_stu_attending
                        & cur_stu_age_ok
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
                                prev_in_scope = prev_in_scope | (
                                    person("ssi", prev_p) > 0
                                )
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
                            if return_components:
                                prev_au_s = person(
                                    "medicaid_ltss_non_delaware_assistance_unit_size",
                                    prev_p,
                                )
                                prev_cs_s = np.asarray(
                                    person(
                                        "medicaid_ltss_has_community_spouse", prev_p
                                    ),
                                    dtype=bool,
                                )
                                prev_in_scope_c = prev_in_scope | np.asarray(
                                    person.marital_unit.any(
                                        prev_in_scope & (prev_au_s == 2) & (~prev_cs_s)
                                    ),
                                    dtype=bool,
                                )
                            else:
                                prev_in_scope_c = prev_in_scope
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
                            prev_stu_age_ok = _stu_age_ok_at(prev_age, prev_p)
                            prev_elig = (
                                stu_state_mask
                                & prev_in_scope
                                & prev_attending
                                & stu_bd
                                & prev_stu_age_ok
                            )
                            if return_components:
                                prev_wi_cal_age, _ = compute_ltss_month_age(
                                    person,
                                    prev_p,
                                    branch_name=branch_name,
                                    calendar_month_attainment=True,
                                )
                                prev_wi_mu_has_abd = (st_t == st_vals.WI) & np.asarray(
                                    person.marital_unit.any(
                                        stu_bd | (prev_wi_cal_age >= 65)
                                    ),
                                    dtype=bool,
                                )
                                prev_stu_bd_couple = stu_bd | prev_wi_mu_has_abd
                            else:
                                prev_stu_bd_couple = stu_bd_couple
                            prev_elig_c = (
                                stu_state_mask
                                & prev_in_scope_c
                                & prev_attending
                                & prev_stu_bd_couple
                                & prev_stu_age_ok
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
                                b9_ssi_infreq_mask
                                | (st_t == st_vals.LA)
                                | (st_t == st_vals.WV)
                                | (st_t == st_vals.MD)
                                | (st_t == st_vals.MN),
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
                            prev_e_gross = _recover_cents(
                                max_(
                                    person(
                                        "medicaid_ltss_qit_adjusted_earned_income",
                                        prev_p,
                                    ),
                                    0,
                                )
                            )
                            if np.any(st_t == st_vals.MD):
                                prev_md_seas = _recover_cents(
                                    person(
                                        "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income",
                                        prev_p.this_year,
                                    )
                                )
                                prev_e_gross = np.where(
                                    (st_t == st_vals.MD) & (prev_md_seas >= 0),
                                    np.maximum(prev_md_seas * 0.5 / 6.0, 0.0),
                                    prev_e_gross,
                                )
                                prev_md_rep_e = person(
                                    "medicaid_ltss_reported_gross_earned_income",
                                    prev_p,
                                )
                                prev_md_ov_e = person(
                                    "medicaid_ltss_gross_earned_income_override",
                                    prev_p,
                                )
                                prev_md_se_mo = np.maximum(
                                    _recover_cents(
                                        person(
                                            "self_employment_income", prev_p.this_year
                                        )
                                    )
                                    / MONTHS_IN_YEAR,
                                    0.0,
                                ) + np.maximum(
                                    _recover_cents(
                                        person(
                                            "sstb_self_employment_income",
                                            prev_p.this_year,
                                        )
                                    )
                                    / MONTHS_IN_YEAR,
                                    0.0,
                                )
                                prev_md_se_ded = np.where(
                                    (st_t == st_vals.MD)
                                    & (prev_md_rep_e == -1)
                                    & (prev_md_ov_e < 0),
                                    0.5 * np.minimum(prev_md_se_mo, prev_e_gross),
                                    0.0,
                                )
                                prev_e_gross = np.maximum(
                                    prev_e_gross - prev_md_se_ded, 0.0
                                )
                            if np.any(st_t == st_vals.WV):
                                prev_wv_census = np.where(
                                    st_t == st_vals.WV,
                                    _recover_cents(
                                        max_(
                                            person(
                                                "wv_medicaid_ltss_census_bureau_wages",
                                                prev_p,
                                            ),
                                            0,
                                        )
                                    ),
                                    0.0,
                                )
                                prev_wv_c_eff = np.minimum(prev_wv_census, prev_e_gross)
                                prev_wv_ovl_raw = _recover_cents(
                                    person(
                                        "wv_medicaid_ltss_infrequent_earned_overlapping_census_wages",
                                        prev_p,
                                    )
                                )
                                prev_wv_ovl = np.where(
                                    prev_wv_ovl_raw >= 0.0,
                                    np.minimum(prev_wv_ovl_raw, prev_wv_c_eff),
                                    prev_wv_c_eff,
                                )
                                prev_e_gross = np.maximum(
                                    prev_e_gross - prev_wv_c_eff,
                                    0.0,
                                )
                                prev_inf_e_raw = np.where(
                                    st_t == st_vals.WV,
                                    np.minimum(
                                        np.maximum(
                                            prev_inf_e_raw
                                            - np.minimum(prev_inf_e_raw, prev_wv_ovl),
                                            0.0,
                                        ),
                                        prev_e_gross,
                                    ),
                                    prev_inf_e_raw,
                                )
                            prev_inf_e = np.minimum(
                                prev_inf_e_raw,
                                np.maximum(prev_inf_e_cap - prev_q_e_used, 0.0),
                            )
                            prev_q_e_used = prev_q_e_used + prev_inf_e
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
                                prev_stu_first = (
                                    (prev_stu_day < prev_nonstu_day)
                                    & (prev_stu_day < 99)
                                    & (prev_nonstu_day < 99)
                                )
                                c_prev_stu_inf_share = np.where(
                                    prev_stu_first,
                                    np.minimum(prev_stu_inf_sum, c_prev_inf_e),
                                    np.minimum(
                                        prev_stu_inf_sum,
                                        np.maximum(
                                            c_prev_inf_e - prev_nonstu_inf_sum, 0.0
                                        ),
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
                        md_stu_earned_base = mn_earned_ssi
                        if np.any(st_t == st_vals.MD):
                            md_seas_s = _recover_cents(
                                person(
                                    "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income",
                                    target_period.this_year,
                                )
                            )
                            has_md_seas_s = (st_t == st_vals.MD) & (md_seas_s >= 0)
                            md_rep_e_s = person(
                                "medicaid_ltss_reported_gross_earned_income",
                                target_period,
                            )
                            md_ov_e_s = person(
                                "medicaid_ltss_gross_earned_income_override",
                                target_period,
                            )
                            md_se_mo_s = np.maximum(
                                _recover_cents(
                                    person(
                                        "self_employment_income",
                                        target_period.this_year,
                                    )
                                )
                                / MONTHS_IN_YEAR,
                                0.0,
                            ) + np.maximum(
                                _recover_cents(
                                    person(
                                        "sstb_self_employment_income",
                                        target_period.this_year,
                                    )
                                )
                                / MONTHS_IN_YEAR,
                                0.0,
                            )
                            md_se_ded_s = np.where(
                                (st_t == st_vals.MD)
                                & (~has_md_seas_s)
                                & (md_rep_e_s == -1)
                                & (md_ov_e_s < 0),
                                0.5 * md_se_mo_s,
                                0.0,
                            )
                            md_stu_earned_base = np.where(
                                has_md_seas_s,
                                np.maximum(md_seas_s * 0.5 / 6.0, 0.0),
                                np.maximum(mn_earned_ssi - md_se_ded_s, 0.0),
                            )
                        cur_stu_ex = np.minimum(
                            np.minimum(stu_mo, md_stu_earned_base),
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
                            cur_stu_first = (
                                (cur_stu_day < cur_nonstu_day)
                                & (cur_stu_day < 99)
                                & (cur_nonstu_day < 99)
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
                mn_earned_after_student = np.maximum(
                    mn_earned_ssi - mn_student_excl, 0.0
                )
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
                # Candidate: us-la:medicaid-ltss-post65-bwe-prior-ssi-basis
                # Candidate: us-wv:medicaid-ltss-post65-bwe-prior-ssi-basis
                # 42 U.S.C. § 1382a(b)(4)(A) requires current blindness and
                # receipt of Title XVI SSI benefits (blind or nonblind
                # disability) for the month before attaining age 65, superseding
                # the narrower "as a blind person" wording in 20 C.F.R.
                # § 416.1112(c)(8).
                bwe_age_elig_t = (
                    (cur_month_age < aged_thr_t)
                    | person(
                        "medicaid_ltss_received_blind_payments_before_age_65",
                        target_period,
                    )
                    | (
                        (
                            (st_t == st_vals.LA)
                            | (st_t == st_vals.WV)
                            | (st_t == st_vals.MD)
                        )
                        & person(
                            "medicaid_ltss_received_disability_payments_before_age_65",
                            target_period,
                        )
                    )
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
                            person(
                                "mi_medicaid_ltss_blind_work_expenses", target_period
                            ),
                            0,
                        )
                    ),
                    0.0,
                )
                p_ks_mn_t = parameters(
                    target_period
                ).gov.hhs.medicaid.eligibility.long_term_care.financial.ks.medically_needy
                ks_raw_irwe_t = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_impairment_related_work_expenses",
                            target_period,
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
                                raw_shared_bwe,
                                float(p_ks_mn_t.blind_work_expense_standard),
                            ),
                            0.0,
                        ),
                        np.where(
                            ks_raw_irwe_t > 0.0,
                            np.maximum(
                                ks_raw_irwe_t,
                                float(
                                    p_ks_mn_t.impairment_related_work_expense_standard
                                ),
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
                    | (st_t == st_vals.LA)
                    | (st_t == st_vals.WV)
                    | (st_t == st_vals.NC)
                    | (st_t == st_vals.NE)
                    | (st_t == st_vals.DC),
                    shared_bwe + mi_specific_bwe,
                    0.0,
                )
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
                ind_known = (
                    set(ind_h.get_known_periods()) if ind_h is not None else set()
                )
                countable_reformed = False
                ind_reformed = False
                sim_ci_ref = getattr(person, "simulation", None)
                if sim_ci_ref is not None:
                    from policyengine_us.tools.ltss_mn_inputs import _is_reformed_in_tbs

                    countable_reformed = _is_reformed_in_tbs(
                        sim_ci_ref.tax_benefit_system,
                        "medicaid_ltss_countable_income",
                        target_period,
                    )
                    ind_reformed = _is_reformed_in_tbs(
                        sim_ci_ref.tax_benefit_system,
                        "medicaid_ltss_individual_countable_income",
                        target_period,
                    )
                direct_holder_override = (
                    (
                        (not ci_abol_t)
                        and countable_h is not None
                        and target_period
                        in (
                            set(countable_h.get_input_periods(branch_name=branch_name))
                            & countable_known
                        )
                    )
                    or (
                        (not ind_abol_t)
                        and ind_h is not None
                        and target_period
                        in (
                            set(ind_h.get_input_periods(branch_name=branch_name))
                            & ind_known
                        )
                    )
                    or (countable_reformed and not ci_abol_t)
                    or (ind_reformed and not ind_abol_t)
                )
                no_gross = (mn_earned == 0.0) & (mn_unearned_gross == 0.0)
                if direct_holder_override:
                    _ref_ci_inc = (
                        eval_reformed_sparse_var_core(
                            person,
                            target_period,
                            parameters,
                            "medicaid_ltss_countable_income",
                            branch_name=branch_name,
                        )
                        if countable_reformed and not ci_abol_t
                        else None
                    )
                    _ref_ind_inc = (
                        eval_reformed_sparse_var_core(
                            person,
                            target_period,
                            parameters,
                            "medicaid_ltss_individual_countable_income",
                            branch_name=branch_name,
                        )
                        if ind_reformed and not ind_abol_t
                        else None
                    )
                    if _ref_ci_inc is not None:
                        inc_t = _ref_ci_inc
                    elif _ref_ind_inc is not None:
                        inc_t = _ref_ind_inc
                    else:
                        inc_t = _with_residual64(
                            person("medicaid_ltss_countable_income", target_period),
                            dir_res_t,
                        )
                    _ci_mk_sim = getattr(person, "simulation", None)
                    _ci_mk_h = (
                        person.get_holder(
                            "medicaid_ltss_countable_income_explicit_marker"
                        )
                        if _ci_mk_sim is not None
                        and "medicaid_ltss_countable_income_explicit_marker"
                        in _ci_mk_sim.tax_benefit_system.variables
                        else None
                    )
                    _ci_mk_in = _ci_mk_h is not None and (
                        target_period
                        in (
                            set(_ci_mk_h.get_input_periods(branch_name=branch_name))
                            & set(_ci_mk_h.get_known_periods(branch_name=branch_name))
                        )
                    )
                    if _ci_mk_in:
                        per_person_direct = np.asarray(
                            person(
                                "medicaid_ltss_countable_income_explicit_marker",
                                target_period,
                            ),
                            dtype=bool,
                        )
                        if countable_reformed or ind_reformed:
                            per_person_direct = per_person_direct | (
                                ((st_t == st_vals.LA) | (st_t == st_vals.WV))
                                | (no_gross & (inc_t > 0.0))
                            )
                    elif countable_reformed or ind_reformed:
                        per_person_direct = (
                            (st_t == st_vals.LA) | (st_t == st_vals.WV)
                        ) | (no_gross & (inc_t > 0.0))
                    else:
                        per_person_direct = no_gross & (inc_t > 0.0)
                    eff_ov_gen = np.where(
                        (st_t == st_vals.LA) | (st_t == st_vals.WV),
                        0.0,
                        general_excl,
                    )
                    abd_mn_ci = np.where(
                        per_person_direct & (~has_ov),
                        np.maximum(inc_t - eff_ov_gen, 0.0),
                        abd_mn_ci,
                    )
                if np.any(has_ov):
                    eff_ov_gen_h = np.where(
                        (st_t == st_vals.LA) | (st_t == st_vals.WV),
                        0.0,
                        general_excl,
                    )
                    abd_mn_ci = np.where(
                        has_ov,
                        np.maximum(ov64 - eff_ov_gen_h, 0.0),
                        abd_mn_ci,
                    )
                exp_explicit = np.asarray(
                    person(
                        "medicaid_ltss_medically_needy_expenses_explicit_marker",
                        target_period,
                    ),
                    dtype=bool,
                )
                exp_t = np.where(
                    exp_explicit,
                    max_(
                        person("medicaid_ltss_medically_needy_expenses", target_period),
                        0,
                    ),
                    0.0,
                )
                exp_res_t = np.where(
                    exp_explicit,
                    person(
                        "medicaid_ltss_medically_needy_expenses_precision_residual",
                        target_period,
                    ),
                    0.0,
                )
                # Prevent a prior month's cost of care or precision residual
                # from carrying forward into unpopulated calendar months in
                # MI (BEM 545), RI (210-RICR-50-00-2 § 2.5(B)(4)), and WI
                # (where WI's 6-month prospective nursing-facility projection
                # runs explicitly on non-acute institutional months below).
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
                            "medicaid_ltss_cost_of_care_precision_residual",
                            target_period,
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
                    and target_period
                    in ind_h.get_input_periods(branch_name=branch_name)
                )
                ci_mk = np.asarray(
                    person(
                        "medicaid_ltss_countable_income_explicit_marker", target_period
                    ),
                    dtype=bool,
                )
                ind_mk = np.asarray(
                    person(
                        "medicaid_ltss_individual_countable_income_explicit_marker",
                        target_period,
                    ),
                    dtype=bool,
                )
                _ci_called_vars = set()
                _reformed_md_ci = eval_reformed_sparse_var_core(
                    person,
                    target_period,
                    parameters,
                    "medicaid_ltss_countable_income",
                    branch_name=branch_name,
                    called_vars=_ci_called_vars,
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
                md_used_scalar_ov = np.zeros(person.count, dtype=bool)
                _ci_row_is_passthrough = np.zeros(person.count, dtype=bool)
                if _reformed_md_ci is not None:
                    wi_gross_ci = np.where(_ref_ci_st, _reformed_md_ci, base_gross_ci)
                    # Batch 10 R29/R30/R31/R32: classify pure identity passthrough
                    # PER ROW using actual runtime variable reads recorded in
                    # _ci_called_vars (spelling-independent across string literals,
                    # module constants, closures, helpers, and adds) so an unchanged
                    # MD applicant retains ABD disregards even when a peer has a
                    # reformed value, and explicit individual overrides still apply.
                    _md_rows_pt = (st_t == st_vals.MD) & ~(
                        (direct_ci_in & ci_mk) | has_ci_ov
                    )
                    if np.any(_md_rows_pt):
                        _ind_ci_pt = _recover_cents(
                            person(
                                "medicaid_ltss_individual_countable_income",
                                target_period,
                            )
                        )
                    else:
                        _ind_ci_pt = None
                    _ci_struct_pt = (not ind_ci_reformed) and (
                        "medicaid_ltss_individual_countable_income" in _ci_called_vars
                    )
                    if _ci_struct_pt:
                        if _ind_ci_pt is not None:
                            _ci_row_is_passthrough = (st_t == st_vals.MD) & (
                                (~_md_rows_pt)
                                | np.isclose(
                                    _recover_cents(_reformed_md_ci),
                                    _ind_ci_pt,
                                    rtol=0.0,
                                    atol=1e-4,
                                )
                            )
                        else:
                            _ci_row_is_passthrough = st_t == st_vals.MD
                    md_used_scalar_ov = md_used_scalar_ov | (
                        (st_t == st_vals.MD) & (~_ci_row_is_passthrough)
                    )
                elif _reformed_md_ind is not None:
                    wi_gross_ci = np.where(_ref_ci_st, _reformed_md_ind, base_gross_ci)
                    md_used_scalar_ov = md_used_scalar_ov | (st_t == st_vals.MD)
                else:
                    wi_gross_ci = base_gross_ci
                md_seasonal_raw_t = _recover_cents(
                    person(
                        "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income",
                        target_period.this_year,
                    )
                )
                has_md_seasonal_t = (
                    (st_t == st_vals.MD)
                    & (md_seasonal_raw_t >= 0)
                    & (~md_used_scalar_ov)
                )
                md_earned_eff = np.where(
                    has_md_seasonal_t,
                    np.maximum(md_seasonal_raw_t * 0.5 / 6.0, 0.0),
                    mn_earned,
                )
                if np.any(has_md_seasonal_t):
                    wi_gross_ci = np.where(
                        has_md_seasonal_t,
                        md_earned_eff + mn_unearned,
                        wi_gross_ci,
                    )
                if direct_ind_in and not ind_abol_t:
                    ind_dir64 = _with_residual64(
                        person(
                            "medicaid_ltss_individual_countable_income", target_period
                        ),
                        ind_ov_res_t,
                    )
                    if np.any(ind_mk):
                        _ind_mk_base = ind_mk
                    else:
                        _ind_mk_base = np.ones_like(has_ov, dtype=bool)
                    use_ind_dir = _ind_mk_base & ~(
                        (st_t == st_vals.MD) & ci_reformed & (~_ci_row_is_passthrough)
                    )
                    wi_gross_ci = np.where(
                        use_ind_dir, np.maximum(ind_dir64, 0.0), wi_gross_ci
                    )
                    md_used_scalar_ov = md_used_scalar_ov | use_ind_dir
                if direct_ci_in and not ci_abol_t:
                    ci_dir64 = _with_residual64(
                        person("medicaid_ltss_countable_income", target_period),
                        ov_res_t,
                    )
                    if np.any(ci_mk):
                        _ci_mk_base = ci_mk
                    else:
                        _ci_mk_base = np.ones_like(has_ov, dtype=bool)
                    use_ci_dir = _ci_mk_base & ~(
                        (st_t == st_vals.MD) & ci_reformed & (~_ci_row_is_passthrough)
                    )
                    wi_gross_ci = np.where(
                        use_ci_dir, np.maximum(ci_dir64, 0.0), wi_gross_ci
                    )
                    md_used_scalar_ov = md_used_scalar_ov | use_ci_dir
                _md_keep_ind_ov = has_ind_ov & ~(
                    (st_t == st_vals.MD) & ci_reformed & (~_ci_row_is_passthrough)
                )
                wi_gross_ci = np.where(
                    has_ci_ov,
                    np.maximum(_with_residual64(ov_t, ov_res_t), 0.0),
                    np.where(
                        _md_keep_ind_ov,
                        np.maximum(ind_ov64, 0.0),
                        wi_gross_ci,
                    ),
                )
                md_used_scalar_ov = md_used_scalar_ov | has_ci_ov | _md_keep_ind_ov
                if return_md_components:
                    return (
                        wi_gross_ci,
                        md_earned_eff,
                        mn_unearned,
                        mn_needs_based_bar,
                        mn_irwe,
                        shared_bwe,
                        mn_student_excl,
                        md_used_scalar_ov,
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
                            cola_r = float(
                                parameters(prev_dec_p).gov.ssa.cola_history.rate
                            )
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
                                    ss_cur_mo
                                    - np.floor(ss_cur_mo / (1.0 + cola_r) + 1e-9),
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
                                # SSA POMS RS 00601.020: dual-entitlement benefits
                                # truncate each entitlement separately down to the
                                # lower dollar before summing, so a legitimate
                                # reported increase (e.g. $1,348 -> $1,387 = $39 at
                                # 2.8% COLA) can exceed a single-benefit floor by
                                # up to $1 per additional entitlement.
                                cola_max_dual = (
                                    np.floor(
                                        ss_prev_mo * cola_r
                                        + 2.0 * (1.0 + cola_r)
                                        + 1e-9
                                    )
                                    if cola_r > 0.0
                                    else np.zeros_like(ss_cur_mo, dtype=np.float64)
                                )
                                ss_prev_cola_cap = np.minimum(
                                    np.maximum(ss_cur_mo - ss_prev_mo, 0.0),
                                    cola_max_dual,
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
                                        np.where(
                                            ss_prev_mo > 0.0, ss_prev_cola_cap, 0.0
                                        ),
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
                            nc_in_window = (
                                target_period.start.month in (1, 2, 3)
                            ) and (cur_nc_cn <= prev_nc_cn)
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
                                _sim_nc = getattr(person, "simulation", None)
                                _bn_nc = (
                                    getattr(_sim_nc, "branch_name", "default")
                                    if _sim_nc is not None
                                    else "default"
                                )
                                _sit_nc = (
                                    _sim_nc.situation_input.get("people", {})
                                    if _sim_nc is not None
                                    and isinstance(
                                        getattr(_sim_nc, "situation_input", None), dict
                                    )
                                    else {}
                                )
                                _pids_nc = list(getattr(person, "ids", ()))

                                def _has_exact_month_input_nc(_vname, _mp):
                                    if _sim_nc is None:
                                        return np.zeros(person.count, dtype=bool)
                                    _h_m = person.get_holder(_vname)
                                    if _h_m is None:
                                        return np.zeros(person.count, dtype=bool)
                                    if _mp not in set(
                                        _h_m.get_input_periods(branch_name=_bn_nc)
                                    ):
                                        return np.zeros(person.count, dtype=bool)
                                    _arr_m = _h_m.get_array(_mp, branch_name=_bn_nc)
                                    _def_v = _h_m.variable.default_value
                                    _cur_b = _sim_nc
                                    _is_br = False
                                    while _cur_b is not None:
                                        _cbn = getattr(_cur_b, "branch_name", "default")
                                        if (
                                            _cbn != "default"
                                            and _h_m._get_array_from_storage(_mp, _cbn)
                                            is not None
                                        ):
                                            _is_br = True
                                            break
                                        _cur_b = getattr(_cur_b, "parent_branch", None)
                                    _neg_sentinel = isinstance(
                                        _def_v, (int, float, np.integer, np.floating)
                                    ) and (float(_def_v) < 0.0)
                                    if (
                                        not _is_br
                                        and _sit_nc
                                        and len(_pids_nc) == person.count
                                        and all(pid in _sit_nc for pid in _pids_nc)
                                    ):
                                        _mask = np.zeros(person.count, dtype=bool)
                                        _any_sit = False
                                        _mp_str = str(_mp)
                                        for _idx, _pid in enumerate(_pids_nc):
                                            _vmap = _sit_nc.get(_pid, {}).get(_vname)
                                            if isinstance(_vmap, dict):
                                                for _pk, _pv in _vmap.items():
                                                    try:
                                                        if (
                                                            str(_pk) == _mp_str
                                                            or pe_periods.period(
                                                                str(_pk)
                                                            )
                                                            == _mp
                                                        ):
                                                            _any_sit = True
                                                            if _pv is None:
                                                                break
                                                            if _neg_sentinel and (
                                                                float(_pv) < 0.0
                                                            ):
                                                                break
                                                            _mask[_idx] = True
                                                            break
                                                    except Exception:
                                                        pass
                                        if _any_sit:
                                            if _arr_m is not None:
                                                _arr_np = np.asarray(_arr_m)
                                                _om = ~_mask
                                                if np.any(_om):
                                                    if _neg_sentinel:
                                                        _nd = (
                                                            np.asarray(
                                                                _arr_np,
                                                                dtype=np.float64,
                                                            )
                                                            >= 0.0
                                                        )
                                                    elif isinstance(
                                                        _def_v, (float, np.floating)
                                                    ):
                                                        _nd = np.asarray(
                                                            _arr_np, dtype=np.float64
                                                        ) != float(_def_v)
                                                    else:
                                                        _nd = _arr_np != _def_v
                                                    if np.any(_nd[_om]):
                                                        _mask = _mask | (_om & _nd)
                                            return _mask
                                    if _arr_m is None:
                                        return np.zeros(person.count, dtype=bool)
                                    _arr_np = np.asarray(_arr_m)
                                    if _neg_sentinel:
                                        return (
                                            np.asarray(_arr_np, dtype=np.float64) >= 0.0
                                        )
                                    if isinstance(_def_v, (float, np.floating)):
                                        return np.asarray(
                                            _arr_np, dtype=np.float64
                                        ) != float(_def_v)
                                    return _arr_np != _def_v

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
                                    _, _prev_ci, _, _, _prev_gross = (
                                        _abd_mn_month_balance_b9(_prev_mp)
                                    )
                                    _prev_is_init = np.asarray(
                                        person(
                                            "medicaid_ltss_is_initial_eligibility_determination",
                                            _prev_mp,
                                        ),
                                        dtype=bool,
                                    )
                                    _prev_init_explicit = np.asarray(
                                        person(
                                            "medicaid_ltss_is_initial_eligibility_determination_explicit_marker",
                                            _prev_mp,
                                        ),
                                        dtype=bool,
                                    )
                                    _prev_set_val = person(
                                        "medicaid_ltss_setting", _prev_mp
                                    )
                                    _prev_in_inst = _has_exact_month_input_nc(
                                        "medicaid_ltss_setting", _prev_mp
                                    ) & (
                                        _prev_set_val
                                        == _prev_set_val.possible_values.INSTITUTIONAL
                                    )
                                    _prev_explicit_mo_inc = np.zeros(
                                        person.count, dtype=bool
                                    )
                                    for _ev_direct, _ev_ov, _ev_mk in (
                                        (
                                            "medicaid_ltss_gross_unearned_income",
                                            "medicaid_ltss_gross_unearned_income_override",
                                            "medicaid_ltss_gross_unearned_income_explicit_marker",
                                        ),
                                        (
                                            "medicaid_ltss_gross_earned_income",
                                            "medicaid_ltss_gross_earned_income_override",
                                            "medicaid_ltss_gross_earned_income_explicit_marker",
                                        ),
                                        (
                                            "medicaid_ltss_countable_income",
                                            "medicaid_ltss_countable_income_override",
                                            "medicaid_ltss_countable_income_explicit_marker",
                                        ),
                                        (
                                            "medicaid_ltss_individual_countable_income",
                                            "medicaid_ltss_individual_countable_income_override",
                                            "medicaid_ltss_individual_countable_income_explicit_marker",
                                        ),
                                    ):
                                        _prev_explicit_mo_inc = (
                                            _prev_explicit_mo_inc
                                            | _has_exact_month_input_nc(
                                                _ev_ov, _prev_mp
                                            )
                                        )
                                        _sim_nc_ev = getattr(person, "simulation", None)
                                        if _sim_nc_ev is not None:
                                            _dh_ev = person.get_holder(_ev_direct)
                                            if _dh_ev is not None and _prev_mp in set(
                                                _dh_ev.get_input_periods(
                                                    branch_name=branch_name
                                                )
                                            ):
                                                _darr_ev = _dh_ev.get_array(
                                                    _prev_mp, branch_name=branch_name
                                                )
                                                if _darr_ev is not None:
                                                    _prev_explicit_mo_inc = (
                                                        _prev_explicit_mo_inc
                                                        | (
                                                            np.asarray(
                                                                person(
                                                                    _ev_mk, _prev_mp
                                                                ),
                                                                dtype=bool,
                                                            )
                                                            & (
                                                                np.asarray(
                                                                    _darr_ev,
                                                                    dtype=np.float64,
                                                                )
                                                                >= 0.0
                                                            )
                                                        )
                                                    )
                                    for _ev_exact in (
                                        "medicaid_ltss_reported_gross_unearned_income",
                                        "medicaid_ltss_reported_gross_earned_income",
                                    ):
                                        _prev_explicit_mo_inc = (
                                            _prev_explicit_mo_inc
                                            | _has_exact_month_input_nc(
                                                _ev_exact, _prev_mp
                                            )
                                        )
                                    # Require explicit April monthly income evidence
                                    # before expiring May COLA: April status alone
                                    # (setting or is_initial=False) without April
                                    # monthly income inputs must NOT expire May COLA
                                    # even when annual Social Security is prorated.
                                    _prev_observed = _prev_explicit_mo_inc
                                    _prev_elig_no_cola = _prev_observed & (
                                        np.round(np.maximum(_prev_ci, 0.0), 6)
                                        <= np.round(_prev_nc_lim, 6)
                                    )
                                    nc_cola_expired = nc_cola_expired | (
                                        (st_t == st_vals.NC)
                                        & (
                                            _prev_elig_no_cola
                                            | (_prev_is_init & _prev_init_explicit)
                                        )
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
                            ne_cola_end_m = int(
                                b11_fin_cur.ne.medically_needy.cola_disregard_end_month
                            )
                            ne_in_window = target_period.start.month <= ne_cola_end_m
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
                    b11_cn_ci = (
                        cn_unearned - cn_unearned_disregard + cn_countable_earned
                    )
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
                        np.where(st_t == st_vals.NH, mn_earned_ssi, mn_earned),
                        mn_irwe,
                        mn_bwe,
                        b11_ov_active,
                        b11_cn_ci,
                        mn_b9_int_div,
                        mn_b9_infreq_u,
                        np.where(excl_state_local_nb, mn_state_local_nb, 0.0),
                        mn_student_excl,
                    )
                return (
                    abd_mn_ci - mn_exp64 - coc64,
                    abd_mn_ci,
                    coc64,
                    mn_exp64,
                    wi_gross_ci,
                )

            va_group = person("va_medicaid_ltss_locality_group", period)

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
                cur_b11_infreq_u64,
                cur_b12_state_local64,
                cur_mn_student_excl64,
            ) = _abd_mn_month_balance_b9(period, return_b11_details=True)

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
                & (
                    np.round(np.maximum(cur_month_balance, 0.0), 6)
                    <= np.round(mi_pil, 6)
                )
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
                        person(
                            "wi_medicaid_ltss_deductible_budget_start_offset", period
                        ),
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
                        bs_has_cs = person(
                            "medicaid_ltss_has_community_spouse", b_start
                        )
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
                            person(
                                "medicaid_ltss_individual_countable_resources", b_start
                            )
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
                                        bs_own_derived > 0,
                                        bs_own_derived,
                                        bs_own_inv_au,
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
                            b_start
                            in bs_sp_cr_h.get_input_periods(branch_name=branch_name)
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
                            b_start
                            in bs_sp_mk_h.get_input_periods(branch_name=branch_name)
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
                                    np.where(
                                        bs_sp_derived > 0, bs_sp_derived, bs_sp_inv
                                    ),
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
                            b_start
                            in bs_csra_h.get_input_periods(branch_name=branch_name)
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
                                bs_sim.tax_benefit_system.parameters.gov,
                                "abolitions",
                                None,
                            )
                            _is_ab = False
                            if _abol is not None and "medicaid_ltss_csra" in getattr(
                                _abol, "children", {}
                            ):
                                try:
                                    _is_ab = bool(
                                        _abol.medicaid_ltss_csra(b_start.start)
                                    )
                                except Exception:
                                    _is_ab = False
                            if _cv is not None and _bv is not None:
                                _cf = _cv.get_formula(b_start)
                                _bf = _bv.get_formula(b_start)
                                _cv_end = getattr(_cv, "end", None)
                                _bv_end = getattr(_bv, "end", None)
                                _cv_end_cuts = _cv_end is not None and str(
                                    _cv_end
                                ) < str(b_start.start)
                                _bv_end_cuts = _bv_end is not None and str(
                                    _bv_end
                                ) < str(b_start.start)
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
                            "medicaid_ltss_is_initial_eligibility_determination",
                            b_start,
                        )
                        bs_await_cents = person(
                            "medicaid_ltss_csra_resources_awaiting_transfer_cents",
                            b_start,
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
                                "medicaid_ltss_community_spouse_refusal_exception",
                                b_start,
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
                                in set(
                                    bs_ref_h.get_input_periods(branch_name=branch_name)
                                )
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
                        _, m_abd_ci, m_coc64, m_exp64, m_ssi_comps = (
                            _abd_mn_month_balance_b9(
                                m_period,
                                in_budget_mask=in_grp,
                                budget_start_period=b_start,
                                return_components=True,
                            )
                        )
                        m_au_wi = person("medicaid_ltss_assistance_unit_size", m_period)
                        m_has_cs_wi = person(
                            "medicaid_ltss_has_community_spouse", m_period
                        )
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
                                person(
                                    "medicaid_ltss_countable_income_override", m_period
                                ),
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
                            m_use_couple_2p = (
                                m_wi_2p_comm & (~m_has_ov_2p) & (~m_ci_mk_2p)
                            )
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
                        m_is_hosp = ltss_is_hospital_inpatient_at(
                            person, m_period, parameters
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
                                cap_ded_k = np.zeros_like(
                                    cur_abd_mn_ci, dtype=np.float64
                                )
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
                                sched_sum_k = np.zeros_like(
                                    cur_abd_mn_ci, dtype=np.float64
                                )
                                flat_sum_k = np.zeros_like(
                                    cur_abd_mn_ci, dtype=np.float64
                                )
                                has_any_n_ci_k = np.zeros_like(
                                    cur_abd_mn_ci, dtype=bool
                                )
                                for j in range(wi_budget_months):
                                    n_ci_j = m_notified_ci_list[j]
                                    has_any_n_ci_k = has_any_n_ci_k | (n_ci_j >= 0.0)
                                    flat_ci_j = m_ci_list[j] if j <= k_idx else ci_at_k
                                    sched_ci_j = np.where(
                                        n_ci_j >= 0.0, n_ci_j, flat_ci_j
                                    )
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
            ri_pp_raw = _recover_cents(
                person("ri_medicaid_ltss_private_pay_rate", period)
            )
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
                ltss_is_hospital_inpatient_at(person, period, parameters),
                0.0,
                cur_coc64,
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
                    np.round(np.maximum(cur_month_balance, 0.0), 6)
                    <= np.round(la_mnies, 6)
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
                ltss_is_hospital_inpatient_at(person, period, parameters), dtype=bool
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
            # Monthly Liability (10A NCAC 23E .0209-.0210; MA-2270 V.C) and KS
            # final institutional client obligation (K.A.R. 129-6-54(d)(2)-(3);
            # KEESM § 8172.2).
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
            ut_csma64 = np.zeros(person.count, dtype=np.float64)
            nd_csma64 = np.zeros(person.count, dtype=np.float64)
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
                    b11_tbs = (
                        b11_sim.tax_benefit_system if b11_sim is not None else None
                    )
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
                                "medicaid_ltss_community_spouse_shelter_expenses",
                                period,
                            ),
                            0,
                        )
                    )
                    b11_flat_max_mmmna_st = (state == states.CA) | (state == states.NY)
                    b11_mmmna64 = np.where(
                        b11_flat_max_mmmna_st,
                        b11_max_m,
                        np.minimum(
                            b11_min_m
                            + np.maximum(b11_sh64 - b11_min_m * b11_sh_r, 0.0),
                            b11_max_m,
                        ),
                    )
                    b11_m_ov = person("medicaid_ltss_mmmna_override", period)
                    b11_m_ov_res = person(
                        "medicaid_ltss_mmmna_override_precision_residual", period
                    )
                    b11_m_dir_res = person(
                        "medicaid_ltss_mmmna_precision_residual", period
                    )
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
                        person(
                            "medicaid_ltss_community_spouse_countable_income", period
                        )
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
                                "mt_medicaid_ltss_court_ordered_spousal_support",
                                period,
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
                    ut_court64 = _recover_cents(
                        max_(
                            person(
                                "ut_medicaid_ltss_court_ordered_spousal_support",
                                period,
                            ),
                            0,
                        )
                    )
                    ut_csma64 = np.where(
                        b11_has_cs & (b11_made_avail >= 0.0),
                        np.minimum(
                            np.maximum(b11_csma_calc64, ut_court64),
                            b11_made_avail,
                        ),
                        0.0,
                    )
                    nd_court64 = _recover_cents(
                        max_(
                            person(
                                "nd_medicaid_ltss_court_ordered_spousal_support",
                                period,
                            ),
                            0,
                        )
                    )
                    nd_csma64 = np.where(
                        b11_has_cs & (b11_made_avail >= 0.0),
                        np.minimum(
                            np.maximum(b11_csma_calc64, nd_court64),
                            b11_made_avail,
                        ),
                        0.0,
                    )
                    ma_court64 = _recover_cents(
                        max_(
                            person(
                                "ma_medicaid_ltss_court_ordered_spousal_support",
                                period,
                            ),
                            0,
                        )
                    )
                    ma_csma64 = np.where(
                        b11_has_cs & (b11_made_avail >= 0.0),
                        np.minimum(
                            np.maximum(b11_csma_calc64, ma_court64),
                            np.maximum(b11_made_avail, 0.0),
                        ),
                        np.where(b11_has_cs & (ma_court64 > 0.0), ma_court64, 0.0),
                    )
                    mn_court64 = _recover_cents(
                        max_(
                            person(
                                "mn_medicaid_ltss_court_ordered_spousal_support",
                                period,
                            ),
                            0,
                        )
                    )
                    mn_csma64 = np.where(
                        b11_has_cs & (b11_made_avail >= 0.0),
                        np.minimum(
                            np.maximum(b11_csma_calc64, mn_court64),
                            np.maximum(b11_made_avail, 0.0),
                        ),
                        np.where(b11_has_cs & (mn_court64 > 0.0), mn_court64, 0.0),
                    )
                    mo_court64 = _recover_cents(
                        max_(
                            person(
                                "mo_medicaid_ltss_court_ordered_spousal_support",
                                period,
                            ),
                            0,
                        )
                    )
                    mo_csma64 = np.where(
                        b11_has_cs & (b11_made_avail >= 0.0),
                        np.minimum(
                            np.maximum(b11_csma_calc64, mo_court64),
                            np.maximum(b11_made_avail, 0.0),
                        ),
                        np.where(b11_has_cs & (mo_court64 > 0.0), mo_court64, 0.0),
                    )
                    ca_court64 = _recover_cents(
                        max_(
                            person(
                                "ca_medicaid_ltss_court_ordered_spousal_support",
                                period,
                            ),
                            0,
                        )
                    )
                    ca_csma64 = np.where(
                        b11_has_cs & ((b11_made_avail >= 0.0) | (ca_court64 > 0.0)),
                        np.maximum(
                            np.minimum(
                                b11_csma_calc64, np.maximum(b11_made_avail, 0.0)
                            ),
                            ca_court64,
                        ),
                        0.0,
                    )
                    ny_court64 = _recover_cents(
                        max_(
                            person(
                                "ny_medicaid_ltss_court_ordered_spousal_support",
                                period,
                            ),
                            0,
                        )
                    )
                    ny_csma64 = np.where(
                        b11_has_cs & ((b11_made_avail >= 0.0) | (ny_court64 > 0.0)),
                        np.maximum(
                            np.minimum(
                                b11_csma_calc64, np.maximum(b11_made_avail, 0.0)
                            ),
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
                        "nc_medicaid_ltss_unmet_medical_needs_precision_residual",
                        period,
                    ),
                ),
                0.0,
            )
            nc_earned_wh64 = _recover_cents(
                max_(person("nc_medicaid_ltss_mandatory_withholdings", period), 0)
            )
            nc_unearned_wh64 = _recover_cents(
                max_(
                    person("nc_medicaid_ltss_unearned_mandatory_withholdings", period),
                    0,
                )
            )
            nc_mand_wh_total64 = nc_earned_wh64 + nc_unearned_wh64
            nc_step1_extra_rate64 = np.maximum(nc_priv_rate64 - wv_proj_coc64, 0.0)
            # DHB-5008B Step I.C.1.b: deduct verified non-discretionary mandatory
            # withholdings in Step I as well as Step II.
            nc_step1_balance = np.maximum(
                wv_balance
                - nc_step1_extra_rate64
                - nc_unmet_med64
                - nc_mand_wh_total64,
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
            # $70 + guardianship fees + non-discretionary mandatory withholdings
            # [unearned for all levels of care; earned limited to ICF/IID] +
            # ICF/IID work incentive) cannot exceed the $242 individual PLA
            # medically needy maintenance level.
            nc_step2_mand_wh64 = nc_unearned_wh64 + np.where(
                nc_is_icf_iid, nc_earned_wh64, 0.0
            )
            nc_total_pna64 = np.minimum(
                nc_pna64 + nc_guard_ded64 + nc_step2_mand_wh64 + nc_icf_work_inc64,
                float(p.nc.medically_needy.income_level),
            )
            nc_fam64 = _recover_cents(
                max_(person("nc_medicaid_ltss_family_allowance", period), 0)
            )
            nc_pml64 = np.maximum(
                cur_wi_gross_ci
                - nc_total_pna64
                - b11_csma64
                - nc_fam64
                - nc_unmet_med64,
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
            ks_is_temp_hosp_from_ltss = np.asarray(
                person(
                    "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
                    period,
                ),
                dtype=bool,
            ) | np.asarray(
                person(
                    "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
                    period,
                ),
                dtype=bool,
            )
            ks_stage1_coc_restore64 = np.where(
                ks_is_temp_hosp_from_ltss & nc_is_hosp_cur, cur_coc64, 0.0
            )
            ks_stage1_balance64 = np.maximum(wv_balance - ks_stage1_coc_restore64, 0.0)
            ks_stage1_ok = np.round(ks_stage1_balance64, 6) <= np.round(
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
                max_(
                    person("medicaid_ltss_impairment_related_work_expenses", period), 0
                )
            )
            ks_bwe_std64 = float(p.ks.medically_needy.blind_work_expense_standard)
            ks_irwe_std64 = float(
                p.ks.medically_needy.impairment_related_work_expense_standard
            )
            ks_inst_we64 = np.where(
                ks_is_blind,
                np.where(
                    ks_raw_bwe64 > 0.0, np.maximum(ks_raw_bwe64, ks_bwe_std64), 0.0
                ),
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
            # KDHE §§ 8150-8151: Stage 2 patient liability uses gross countable
            # income INCLUDING Stage 1 interest/dividend exclusions and irregular
            # income exclusions (both unearned and earned; cur_mn_earned64 is
            # already raw gross earned income before Stage 1 irregular earnings).
            # KDHE § 8112.3(3): ordinary general-hospital stays (not temporary
            # reserve-day hospitalizations from an NF or ICF/IID) use Stage 1
            # medically needy spenddown without establishing facility patient
            # liability.
            ks_stage2_gross_ci64 = cur_wi_gross_ci + np.where(
                ~cur_b11_ov_active, cur_b11_int_div64 + cur_b11_infreq_u64, 0.0
            )
            ks_client_obligation64 = np.maximum(
                ks_stage2_gross_ci64
                - ks_earned_ded64
                - ks_pna64
                - b11_csma64
                - ks_fam64,
                0.0,
            )
            ks_is_general_hosp = nc_is_hosp_cur & (~ks_is_temp_hosp_from_ltss)
            ks_stage2_coc64 = np.where(
                ks_is_temp_hosp_from_ltss, cur_coc64, wv_proj_coc64
            )
            ks_stage2_ok = np.where(
                ks_is_general_hosp,
                True,
                np.round(ks_client_obligation64, 6)
                <= np.round(ks_stage2_coc64 + cur_mn_exp64, 6),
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
                    person(
                        "ne_medicaid_ltss_private_health_insurance_premiums", period
                    ),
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
                            float(
                                p.ne.medically_needy.categorically_needy_income_level
                            ),
                            6,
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
            # disregard. Under Manual § 463-1(A)(1) and 42 CFR § 435.832, post-
            # eligibility contribution uses total gross income (restoring ordinary
            # interest/dividends and irregular unearned income excluded in Stage 1
            # SSI eligibility). Deducts min(earned, $125), PNA ($45 long-term, or
            # $382 1-person BMS for single/no-community-spouse short-term return-
            # home stays <= 6 months), verified/made-available CSMA (with Utah
            # Code § 26B-3-111 court-ordered floor), dependent family allowance,
            # and health insurance premiums / incurred medical expenses.
            # Candidate: us-ut:medicaid-ltss-cost-of-care-equality
            # Under R414-304-11(15) and Manual § 463-1(C)(2), a contribution equal
            # to or less than the facility private-pay rate (falling back to
            # non-acute cost_of_care) is eligible, governing over § 463(A)(1)'s
            # summary phrasing ("must be less than").
            ut_has_cs = np.asarray(
                person("medicaid_ltss_has_community_spouse", period), dtype=bool
            )
            cur_post_elig_gross64 = cur_wi_gross_ci + np.where(
                ~cur_b11_ov_active,
                cur_b11_int_div64 + cur_b11_infreq_u64 + cur_b12_state_local64,
                0.0,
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
            ut_cont_ssi64 = np.where(
                ~cur_b11_ov_active,
                np.minimum(
                    _recover_cents(
                        max_(
                            person("ut_medicaid_ltss_continued_ssi_ssp_income", period),
                            0,
                        )
                    ),
                    cur_post_elig_gross64,
                ),
                0.0,
            )
            ut_contribution64 = np.maximum(
                cur_post_elig_gross64
                - ut_cont_ssi64
                - ut_earned_ded64
                - ut_pna64
                - ut_csma64
                - ut_fam64
                - cur_mn_exp64,
                0.0,
            )
            ut_pp_t = person("ut_medicaid_ltss_private_pay_rate", period)
            ut_pp_res = person(
                "ut_medicaid_ltss_private_pay_rate_precision_residual", period
            )
            ut_pp_raw = np.where(
                ut_pp_res != 0,
                _with_residual64(ut_pp_t, ut_pp_res),
                _recover_cents(ut_pp_t),
            )
            # Utah Manual § 215-4 covers >30-day medical institutions including
            # hospitals when an explicit private-pay rate is supplied; apply the
            # acute-hospital restriction only to the projected-cost fallback.
            ut_care_cap64 = np.where(
                ut_pp_raw >= 0.0,
                ut_pp_raw,
                wv_proj_coc64,
            )
            ut_institutional_mn_eligible = (
                (state == states.UT)
                & (setting == settings.INSTITUTIONAL)
                & (np.round(ut_contribution64, 6) <= np.round(ut_care_cap64, 6))
            )
            # Montana (MCA § 53-6-131; ARM 37.82.1313, 37.82.1320(2),(4),(6)-(9);
            # Montana DPHHS ABD 013, ABD 805-1, ABD 805-2, CMA 002): pure
            # institutional CN/MN + post-eligibility patient-liability state with
            # no 300% cap and no $391 community deduction for institutional
            # applicants. Eligibility / institutional medical need MUST be
            # established BEFORE post-eligibility spousal/family deductions:
            # SSI-method net income (cur_abd_mn_ci) must be <= $30 CN OR meet the
            # $525 MNIL spenddown after crediting non-acute institutional care and
            # incurred medical expenses (cur_abd_mn_ci - care - exp <= $525).
            # Post-eligibility patient liability uses gross countable income
            # (restoring ordinary interest & irregular unearned income) minus
            # min(earned, $65), $50 PNA, unmarried-only $525 home maintenance when
            # eligible (ABD 805-2: nb_persons == 1, excluding dual-institutional
            # spouses), married CSMA with court-ordered floor & dependent family
            # allowance, and incurred medical expenses, and must be <= non-acute
            # cost of care (unless categorically needy <= $30).
            mt_cn_ok = np.round(cur_abd_mn_ci, 6) <= np.round(
                float(p.mt.medically_needy.categorically_needy_income_level), 6
            )
            mt_mn_elig_ok = np.round(
                np.maximum(cur_abd_mn_ci - wv_proj_coc64 - cur_mn_exp64, 0.0), 6
            ) <= np.round(float(p.mt.medically_needy.income_level), 6)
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
            mt_is_unmarried = np.asarray(
                person.marital_unit.nb_persons() == 1, dtype=bool
            )
            mt_hma64 = np.where(
                (~ut_has_cs) & mt_is_unmarried & mt_hma_elig,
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
                cur_post_elig_gross64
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
                    mt_cn_ok
                    | (
                        mt_mn_elig_ok
                        & (
                            np.round(mt_patient_liability64, 6)
                            <= np.round(wv_proj_coc64, 6)
                        )
                    )
                )
            )
            # North Dakota (N.D.C.C. § 50-24.1-02.6(6); 2025 HB 1485 § 2; N.D.
            # Admin. Code §§ 75-02-02.1-24(5)(b), -34(6), -38.1, -40, -41, -41.1;
            # ND HHS Manual §§ 510-05-85-25, -85-40, -85-45, Manual Letter 3851):
            # 209(b) pure institutional recipient-liability state with no 300% cap.
            # Disregards statutory non-income (including reduced $90 VA pension),
            # liquid-asset interest/dividends, and mandatory FICA/Medicare payroll
            # taxes (7.65% default or explicit deduction). Deducts nursing care
            # income level / PNA ($118 eff. July 2026 / $115 prior; ICF-ID
            # $153/$149; physician-certified short-term return-home 90% FPL MNIL
            # $1,197 eff. Apr. 2026 / $1,174 prior — available regardless of
            # community spouse per Manual Letter 3851), verified/made-available
            # CSMA (with court-ordered floor), dependent family allowance, health/
            # LTCI premiums and incurred medical expenses, and guardian/conservator
            # fees up to 5% of regular (non-lump-sum) countable gross income
            # (§ 75-02-02.1-38.1(3)(f)). Up to $15/mo of prior unpaid medical
            # expenses subtracts ONLY from non-LTCI/non-VA-A&A recipient liability
            # (removing LTCI already inside reported gross before subtracting up to
            # $15, then adding LTCI and VA Aid & Attendance back once — never
            # double-counting LTCI per § 75-02-02.1-34(6) & 510-05-85-25). Under
            # § 75-02-02.1-24(5)(b), an institutionalized spouse with a community
            # spouse must also satisfy the separate pre-spousal-allowance ceiling
            # (countable income less FICA/PNA/guardian <= care + medical + MNIL).
            # Eligible iff separate spousal ceiling holds AND (remaining recipient
            # liability <= $0 OR strictly < non-acute cost of care).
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
            # N.D.A.C. § 75-02-02.1-40(2)(e) & Manual Letter 3851: short-stay MNIL
            # applies ONLY to nursing facilities (not ICF/IID), and when both
            # spouses have temporary nursing-facility stays, ONLY one spouse
            # receives the MNIL while the other receives the standard NF PNA.
            nd_short_term_nf = nd_short_term & (~nd_is_icf_iid)
            nd_short_term_eff = nd_short_term_nf.copy()
            is_nd_st_mask = np.asarray(state == states.ND, dtype=bool)
            if np.any(nd_short_term_nf & is_nd_st_mask):
                mu_ids_nd = np.asarray(person.marital_unit.members_entity_id)
                seen_mu_nd = set()
                for idx_nd in range(person.count):
                    if nd_short_term_nf[idx_nd] and is_nd_st_mask[idx_nd]:
                        mid_nd = int(mu_ids_nd[idx_nd])
                        if mid_nd in seen_mu_nd:
                            nd_short_term_eff[idx_nd] = False
                        else:
                            seen_mu_nd.add(mid_nd)
            nd_pna64 = np.where(
                nd_short_term_eff,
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
            nd_ltci64 = _recover_cents(
                max_(person("medicaid_ltss_long_term_care_insurance_income", period), 0)
            )
            nd_va_aa64 = np.where(
                ~cur_b11_ov_active,
                _recover_cents(
                    max_(
                        person("medicaid_ltss_va_aid_and_attendance_income", period), 0
                    )
                ),
                0.0,
            )
            # LTCI is excluded from countable income under N.D.A.C. § 75-02-02.1-34(6)
            # for both the pre-spousal ceiling (§ 75-02-02.1-24(5)(b)) and the 5%
            # guardian-fee cap (§ 75-02-02.1-38.1(3)(f)), then applied directly to
            # care without being offset by the <= $15 prior unpaid medical cap.
            nd_gross_ex_ltci64 = np.maximum(cur_wi_gross_ci - nd_ltci64, 0.0)
            nd_lump_sum64 = _recover_cents(
                max_(person("nd_medicaid_ltss_nonrecurring_lump_sum_income", period), 0)
            )
            nd_regular_gross64 = np.maximum(nd_gross_ex_ltci64 - nd_lump_sum64, 0.0)
            nd_guard_raw64 = _recover_cents(
                max_(person("nd_medicaid_ltss_guardian_conservator_fees", period), 0)
            )
            nd_guard64 = np.minimum(
                nd_guard_raw64,
                float(p.nd.medically_needy.guardian_fee_rate) * nd_regular_gross64,
            )
            nd_non_med_liab64 = np.maximum(
                nd_gross_ex_ltci64
                - nd_fica64
                - nd_pna64
                - nd_csma64
                - nd_fam64
                - cur_mn_exp64
                - nd_guard64,
                0.0,
            )
            nd_prior_med64 = np.minimum(
                _recover_cents(
                    max_(
                        person(
                            "nd_medicaid_ltss_prior_unpaid_medical_expenses", period
                        ),
                        0,
                    )
                ),
                float(p.nd.medically_needy.prior_unpaid_medical_cap),
            )
            nd_remaining_liab64 = (
                np.maximum(nd_non_med_liab64 - nd_prior_med64, 0.0)
                + nd_ltci64
                + nd_va_aa64
            )
            # N.D. Admin. Code § 75-02-02.1-24(5)(b): separate pre-spousal-allowance
            # income ceiling for an institutionalized spouse with a community spouse.
            nd_spousal_ceiling_ok = (~ut_has_cs) | (
                np.round(
                    np.maximum(
                        nd_gross_ex_ltci64 - nd_fica64 - nd_pna64 - nd_guard64, 0.0
                    ),
                    6,
                )
                <= np.round(
                    wv_proj_coc64
                    + cur_mn_exp64
                    + float(p.nd.medically_needy.income_level),
                    6,
                )
            )
            nd_institutional_mn_eligible = (
                (state == states.ND)
                & (setting == settings.INSTITUTIONAL)
                & nd_spousal_ceiling_ok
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
            ma_wh_raw = person(
                "ma_medicaid_ltss_qualifying_salary_withholdings", period
            )
            ma_wh_in64 = np.where(
                np.asarray(ma_wh_raw, dtype=np.float64) >= 0.0,
                _recover_cents(ma_wh_raw),
                -1.0,
            )
            p_fica_ma = parameters(period).gov.irs.payroll
            ma_ss_cap_ann = float(p_fica_ma.social_security.cap)
            ma_prior_same_emp_raw = person(
                "ma_medicaid_ltss_prior_ytd_same_employer_wages", period
            )
            ma_prior_same_emp_in64 = np.where(
                np.asarray(ma_prior_same_emp_raw, dtype=np.float64) >= 0.0,
                _recover_cents(ma_prior_same_emp_raw),
                -1.0,
            )

            def _ma_employer_wages_at(p_eval, earned_eff64):
                # 26 U.S.C. § 3102: employer FICA withholding (6.2% OASDI, 1.45%
                # Medicare, 0.9% Additional Medicare over $200k YTD) applies only
                # to employer wages, not net self-employment income (SECA). When
                # monthly gross work income is explicitly reported, treat 100% of
                # that reported monthly earned amount as employee wages UNLESS the
                # caller supplies ma_medicaid_ltss_reported_monthly_self_employment_income
                # (>= 0) — never infer monthly employee wages from annual SE/SSTB
                # averages (Batch 13 R11 P1 #5).
                se_ann = np.maximum(
                    _recover_cents(person("self_employment_income", p_eval.this_year)),
                    0.0,
                ) + np.maximum(
                    _recover_cents(
                        person("sstb_self_employment_income", p_eval.this_year)
                    ),
                    0.0,
                )
                emp_raw_ann = np.maximum(
                    np.asarray(
                        person("employment_income", p_eval.this_year), dtype=np.float64
                    ),
                    0.0,
                )
                # 26 U.S.C. § 3121(a): FICA wages exclude qualified Section 125
                # pretax health insurance premiums, HSA payroll contributions, and
                # dependent care benefits (computed by `payroll_tax_gross_wages`).
                fica_wages_ann = np.maximum(
                    np.asarray(
                        person("payroll_tax_gross_wages", p_eval.this_year),
                        dtype=np.float64,
                    ),
                    0.0,
                )
                fica_pretax_ann = np.maximum(
                    np.asarray(
                        person("fica_pre_tax_contributions", p_eval.this_year),
                        dtype=np.float64,
                    ),
                    0.0,
                )
                emp_raw_mo = emp_raw_ann / float(MONTHS_IN_YEAR)
                fica_wages_mo = fica_wages_ann / float(MONTHS_IN_YEAR)
                fica_pretax_mo = fica_pretax_ann / float(MONTHS_IN_YEAR)
                se_mo = se_ann / float(MONTHS_IN_YEAR)
                rep_e_p = np.asarray(
                    person("medicaid_ltss_reported_gross_earned_income", p_eval),
                    dtype=np.float64,
                )
                ov_e_p = np.asarray(
                    person("medicaid_ltss_gross_earned_income_override", p_eval),
                    dtype=np.float64,
                )
                rep_se_raw = person(
                    "ma_medicaid_ltss_reported_monthly_self_employment_income", p_eval
                )
                rep_se_p = np.asarray(rep_se_raw, dtype=np.float64)
                is_explicit_e = (rep_e_p >= 0.0) | (ov_e_p >= 0.0)
                explicit_wages = np.maximum(
                    np.where(
                        rep_se_p >= 0.0,
                        np.maximum(
                            earned_eff64 - _recover_cents(max_(rep_se_raw, 0)), 0.0
                        ),
                        earned_eff64,
                    )
                    - fica_pretax_mo,
                    0.0,
                )
                # 26 U.S.C. § 3102(a) & § 3121(a): FICA employee payroll withholding
                # applies to FICA-taxable employee wages (`payroll_tax_gross_wages`)
                # and is never reduced by a Schedule C self-employment business loss
                # netted inside ssi_earned_income.
                fallback_wages = np.where(
                    emp_raw_mo > 0.0,
                    fica_wages_mo,
                    np.maximum(earned_eff64 - se_mo - fica_pretax_mo, 0.0),
                )
                return np.where(
                    is_explicit_e,
                    explicit_wages,
                    fallback_wages,
                )

            ma_cur_emp_wages64 = _ma_employer_wages_at(period, cur_mn_earned64)
            ma_ytd_prior_earned64 = np.zeros(person.count, dtype=np.float64)
            if period.start.month > 1 and np.any(
                (state == states.MA)
                & (~cur_b11_ov_active)
                & (ma_wh_in64 < 0.0)
                & (ma_prior_same_emp_in64 < 0.0)
                & (ma_cur_emp_wages64 > 0.0)
            ):
                # Walk forward from Jan (or from any earlier month's explicit
                # ma_medicaid_ltss_prior_ytd_same_employer_wages snapshot) so a Feb
                # $184,500 snapshot plus $20,000 Feb wages yields $204,500 in March.
                for _pm_ma in range(1, period.start.month):
                    _prev_p_ma = period.offset(_pm_ma - period.start.month, "month")
                    _prev_snap_raw = person(
                        "ma_medicaid_ltss_prior_ytd_same_employer_wages", _prev_p_ma
                    )
                    _prev_snap_has = np.asarray(_prev_snap_raw, dtype=np.float64) >= 0.0
                    if np.any(_prev_snap_has):
                        ma_ytd_prior_earned64 = np.where(
                            _prev_snap_has,
                            _recover_cents(_prev_snap_raw),
                            ma_ytd_prior_earned64,
                        )
                    _prev_e_ma, _ = compute_medicaid_ltss_gross_earned_effective64(
                        person, _prev_p_ma, parameters, branch_name=branch_name
                    )
                    _prev_w_ma = _ma_employer_wages_at(_prev_p_ma, _prev_e_ma)
                    ma_ytd_prior_earned64 = ma_ytd_prior_earned64 + _prev_w_ma
            ma_prior_ytd64 = np.where(
                ma_prior_same_emp_in64 >= 0.0,
                ma_prior_same_emp_in64,
                ma_ytd_prior_earned64,
            )
            ma_ss_cap_rem = np.maximum(ma_ss_cap_ann - ma_prior_ytd64, 0.0)
            ma_addl_med_thr = float(p_fica_ma.medicare.additional.withholding_threshold)
            ma_addl_med_rate = float(p_fica_ma.medicare.additional.rate)
            ma_addl_med_taxable = np.maximum(
                ma_prior_ytd64 + ma_cur_emp_wages64 - ma_addl_med_thr, 0.0
            ) - np.maximum(ma_prior_ytd64 - ma_addl_med_thr, 0.0)

            # 26 U.S.C. § 3102 / 26 C.F.R. § 31.3102-1 / IRS Pub. 15: round each
            # employer FICA withholding component to the nearest cent, assuming a
            # single payroll event per month (callers with multiple paychecks whose
            # per-check cent rounding differs can supply explicit
            # ma_medicaid_ltss_qualifying_salary_withholdings).
            def _round_cent(arr64):
                return np.floor(arr64 * 100.0 + 0.5 + 1e-9) / 100.0

            ma_default_fica64 = (
                _round_cent(
                    np.minimum(ma_cur_emp_wages64, ma_ss_cap_rem)
                    * float(p_fica_ma.social_security.rate.employee)
                )
                + _round_cent(
                    ma_cur_emp_wages64 * float(p_fica_ma.medicare.rate.employee)
                )
                + _round_cent(ma_addl_med_taxable * ma_addl_med_rate)
            )
            ma_withhold64 = np.where(
                ~cur_b11_ov_active,
                np.where(
                    ma_wh_in64 >= 0.0,
                    np.minimum(ma_wh_in64, cur_mn_earned64),
                    np.minimum(ma_default_fica64, cur_mn_earned64),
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
            # 130 CMR 520.015(A): the income of any individual who is a verified
            # SSI or EAEDC recipient is noncountable in full.
            from policyengine_us.tools.ltss_mn_inputs import (
                ma_verified_ssi_and_eaedc_flags,
            )

            ma_v_ssi_inc, ma_v_eaedc_inc = ma_verified_ssi_and_eaedc_flags(
                person, period, branch_name=branch_name
            )
            ma_is_ssi_recipient = ma_v_ssi_inc | ma_v_eaedc_inc
            ma_countable_net64 = np.where(
                ma_is_ssi_recipient & (~cur_b11_ov_active),
                0.0,
                np.maximum(cur_wi_gross_ci - ma_withhold64 - ma_earned_ded64, 0.0),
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
            ma_ded_met_now = (ma_ded_bills64 > 0.0) & (
                np.round(ma_ded_bills64, 6) >= np.round(ma_6mo_ded64, 6)
            )
            # 130 CMR 520.031(B) & 520.035 (Batch 13 R17 P1 #5): Once the 6-month
            # deductible is met in an earlier month of the continuous MA
            # institutional stay (back = 1..5 for a 6-month deductible period),
            # eligibility persists through the remainder of that 6-month period
            # while the deductible does not exceed the satisfied bills.
            ma_ded_met_prior = np.zeros(person.count, dtype=bool)
            ma_need_prior_ded = (
                (state == states.MA)
                & (setting == settings.INSTITUTIONAL)
                & (~ma_ded_met_now)
                & (np.round(ma_ppa64, 6) > np.round(wv_proj_coc64, 6))
            )
            if np.any(ma_need_prior_ded) and int(ma_ded_mos) > 1:
                _ma_sim_d = getattr(person, "simulation", None)
                _ma_ded_h = (
                    person.get_holder("ma_medicaid_ltss_six_month_deductible_bills")
                    if _ma_sim_d is not None
                    else None
                )
                _ma_ded_in_ps = (
                    set(_ma_ded_h.get_input_periods(branch_name=branch_name))
                    if _ma_ded_h is not None
                    else set()
                )
                from policyengine_us.tools.ltss_mn_inputs import (
                    _is_reformed_in_tbs as _ma_is_var_ref,
                )

                _ma_ded_ref = _ma_sim_d is not None and _ma_is_var_ref(
                    _ma_sim_d.tax_benefit_system,
                    "ma_medicaid_ltss_six_month_deductible_bills",
                    period,
                )
                if _ma_ded_in_ps or _ma_ded_ref:
                    # Batch 13 R18/R19 P1 #4 (130 CMR 520.029-.035): Anchor the
                    # 6-month deductible period to an explicit initial eligibility
                    # determination month when supplied (e.g. April -> April-Sept),
                    # falling back to the start of the continuous MA institutional
                    # stay when no explicit initial determination anchor is given.
                    _ma_init_h = (
                        person.get_holder(
                            "medicaid_ltss_is_initial_eligibility_determination"
                        )
                        if _ma_sim_d is not None
                        else None
                    )
                    _ma_init_mk_h = (
                        person.get_holder(
                            "medicaid_ltss_is_initial_eligibility_determination_explicit_marker"
                        )
                        if _ma_sim_d is not None
                        and "medicaid_ltss_is_initial_eligibility_determination_explicit_marker"
                        in _ma_sim_d.tax_benefit_system.variables
                        else None
                    )
                    _ma_init_in_ps = (
                        set(_ma_init_h.get_input_periods(branch_name=branch_name))
                        if _ma_init_h is not None
                        else set()
                    )
                    _ma_init_mk_in_ps = (
                        set(_ma_init_mk_h.get_input_periods(branch_name=branch_name))
                        if _ma_init_mk_h is not None
                        else set()
                    )

                    _ma_ded_start_h = (
                        person.get_holder("ma_medicaid_ltss_is_deductible_period_start")
                        if _ma_sim_d is not None
                        and "ma_medicaid_ltss_is_deductible_period_start"
                        in _ma_sim_d.tax_benefit_system.variables
                        else None
                    )
                    _ma_ded_start_ps = (
                        set(_ma_ded_start_h.get_input_periods(branch_name=branch_name))
                        if _ma_ded_start_h is not None
                        else set()
                    )

                    def _ma_has_prior_window_bills(_p_chk):
                        """Return True where verified deductible bills > 0 already
                        exist in the prior 1..5 months of the current MA stay, so a
                        later initial eligibility determination (e.g. June
                        determination after April application and May bills) never
                        resets an already-open 6-month deductible period (130 CMR
                        520.029-.031)."""
                        _has_pb = np.zeros(person.count, dtype=bool)
                        _act_pb = np.ones(person.count, dtype=bool)
                        for _pb_k in range(1, int(ma_ded_mos)):
                            if not np.any(_act_pb):
                                break
                            _pb_p = _p_chk.offset(-_pb_k, "month")
                            _pb_in = (
                                _act_pb
                                & (person.household("state_code", _pb_p) == states.MA)
                                & (
                                    person("medicaid_ltss_setting", _pb_p)
                                    == settings.INSTITUTIONAL
                                )
                            )
                            _act_pb = _pb_in
                            if not np.any(_pb_in):
                                break
                            if _ma_ded_ref or any(
                                _dp.contains(_pb_p) for _dp in _ma_ded_in_ps
                            ):
                                _pb_v = np.asarray(
                                    person(
                                        "ma_medicaid_ltss_six_month_deductible_bills",
                                        _pb_p,
                                    ),
                                    dtype=np.float64,
                                )
                                _has_pb |= _pb_in & (_pb_v > 0.0)
                            if _pb_p in _ma_ded_start_ps:
                                _pb_st = np.asarray(
                                    person(
                                        "ma_medicaid_ltss_is_deductible_period_start",
                                        _pb_p,
                                    ),
                                    dtype=bool,
                                )
                                _has_pb |= _pb_in & _pb_st
                        return _has_pb

                    def _ma_explicit_init_true(_p_chk):
                        _explicit_start = (
                            np.asarray(
                                person(
                                    "ma_medicaid_ltss_is_deductible_period_start",
                                    _p_chk,
                                ),
                                dtype=bool,
                            )
                            if _p_chk in _ma_ded_start_ps
                            else np.zeros(person.count, dtype=bool)
                        )
                        if _p_chk not in _ma_init_in_ps:
                            return _explicit_start
                        _v_i = np.asarray(
                            person(
                                "medicaid_ltss_is_initial_eligibility_determination",
                                _p_chk,
                            ),
                            dtype=bool,
                        )
                        if _p_chk in _ma_init_mk_in_ps:
                            _m_i = np.asarray(
                                person(
                                    "medicaid_ltss_is_initial_eligibility_determination_explicit_marker",
                                    _p_chk,
                                ),
                                dtype=bool,
                            )
                            _v_i = _v_i & _m_i
                        if np.any(_v_i):
                            _v_i = _v_i & (~_ma_has_prior_window_bills(_p_chk))
                        return _explicit_start | _v_i

                    _ma_is_init_cur = _ma_explicit_init_true(period)
                    _ma_set_h = (
                        person.get_holder("medicaid_ltss_setting")
                        if _ma_sim_d is not None
                        else None
                    )
                    _ma_set_ps = (
                        set(_ma_set_h.get_input_periods(branch_name=branch_name))
                        if _ma_set_h is not None
                        else set()
                    )
                    _ma_min_sp = min(_ma_set_ps) if _ma_set_ps else None
                    _ma_max_walk = 240
                    if _ma_min_sp is not None:
                        _ma_max_walk = max(
                            1,
                            min(
                                (period.start.year - _ma_min_sp.start.year) * 12
                                + (period.start.month - _ma_min_sp.start.month)
                                + 1,
                                240,
                            ),
                        )
                    _ma_stay_elapsed = np.zeros(person.count, dtype=np.int64)
                    _ma_walk_act = ma_need_prior_ded & (~_ma_is_init_cur)
                    for _mw_k in range(1, _ma_max_walk + 1):
                        if not np.any(_ma_walk_act):
                            break
                        _mw_p = period.offset(-_mw_k, "month")
                        if _ma_min_sp is not None and _mw_p < _ma_min_sp:
                            break
                        _mw_in = (
                            _ma_walk_act
                            & (person.household("state_code", _mw_p) == states.MA)
                            & (
                                person("medicaid_ltss_setting", _mw_p)
                                == settings.INSTITUTIONAL
                            )
                        )
                        _ma_stay_elapsed = np.where(_mw_in, _mw_k, _ma_stay_elapsed)
                        _mw_hit_init = _mw_in & _ma_explicit_init_true(_mw_p)
                        _ma_walk_act = _mw_in & (~_mw_hit_init)
                    _ma_max_back = np.where(
                        _ma_is_init_cur, 0, _ma_stay_elapsed % int(ma_ded_mos)
                    )
                    _still_ma_ded = ma_need_prior_ded & (~_ma_is_init_cur)
                    ma_cum_ded_bills64 = np.where(
                        ma_ded_bills64 > 0.0, ma_ded_bills64, 0.0
                    )
                    for _ma_back in range(1, int(ma_ded_mos)):
                        _still_ma_ded = _still_ma_ded & (_ma_back <= _ma_max_back)
                        if not np.any(_still_ma_ded):
                            break
                        _pm_ma = period.offset(-_ma_back, "month")
                        _pm_st = person.household("state_code", _pm_ma)
                        _pm_set = person("medicaid_ltss_setting", _pm_ma)
                        _still_ma_ded = (
                            _still_ma_ded
                            & (_pm_st == states.MA)
                            & (_pm_set == settings.INSTITUTIONAL)
                        )
                        if not np.any(_still_ma_ded):
                            break
                        if not _ma_ded_ref and not any(
                            _dp.contains(_pm_ma) for _dp in _ma_ded_in_ps
                        ):
                            continue
                        _pm_b32 = max_(
                            person(
                                "ma_medicaid_ltss_six_month_deductible_bills", _pm_ma
                            ),
                            0,
                        )
                        _pm_bres = person(
                            "ma_medicaid_ltss_six_month_deductible_bills_precision_residual",
                            _pm_ma,
                        )
                        _pm_b64 = np.where(
                            _pm_bres != 0,
                            np.maximum(
                                np.asarray(_pm_b32, dtype=np.float32).astype(np.float64)
                                + np.asarray(_pm_bres, dtype=np.float32).astype(
                                    np.float64
                                ),
                                0.0,
                            ),
                            _recover_cents(_pm_b32),
                        )
                        # Batch 13 R19/R20 P1 #2 (130 CMR 520.032-.035): Cumulate
                        # verified unpaid medical bills across months in the SAME
                        # 6-month deductible period (e.g. $25k Feb + $25k Mar = $50k
                        # >= $47,563.20 passes in March), and carry prior bills
                        # toward a revised lower deductible when income drops.
                        ma_cum_ded_bills64 = ma_cum_ded_bills64 + np.where(
                            _still_ma_ded & (_pm_b64 > 0.0), _pm_b64, 0.0
                        )
                    ma_ded_met_prior = (
                        ma_need_prior_ded
                        & (~_ma_is_init_cur)
                        & (ma_cum_ded_bills64 > 0.0)
                        & (np.round(ma_cum_ded_bills64, 6) >= np.round(ma_6mo_ded64, 6))
                    )
            ma_institutional_mn_eligible = (
                (state == states.MA)
                & (setting == settings.INSTITUTIONAL)
                & (
                    (np.round(ma_ppa64, 6) <= np.round(wv_proj_coc64, 6))
                    | ma_ded_met_now
                    | ma_ded_met_prior
                )
            )
            # Minnesota (Minn. Stat. §§ 256B.056 subds. 4(a), 4(f), 5c(b)(2),
            # 256B.0575 subd. 1(a)-(b), 256B.058, 256B.35, 256B.36; MN DHS EPM
            # §§ 2.3.3.3.2, 2.4.2.5, 2.4.2.5.1 & Appendix F): pure institutional LTC
            # income-contribution screen with no 300% cap. Counts VA Aid & Attendance
            # and ordinary bank interest; deducts tagged SSI (Minn. Stat. § 256B.35),
            # qualifying garnished child support / divorce maintenance, CPI-indexed
            # PNA ($132 in 2026 / $128 in 2025) PLUS single/same-day-couple
            # <=3-month 100% FPG home maintenance allowance ($1,330 eff. Jul 2026 /
            # $1,305 prior, stacked with PNA per Minn. Stat. § 256B.0575 subd. 1(a)-(b)
            # and allocated to one eligible ongoing-LTC spouse per marital unit),
            # special disabled work allowance ($80 + work expenses capped at earned
            # income ONLY for SSA/SMRT-certified disabled residents under an
            # individual plan of rehabilitation per § 256B.36), guardian/conservator
            # fees up to min(5% of gross, $100), verified/made-available CSMA (with
            # court-ordered floor), family allocation, and health premiums / medical
            # expenses. Per Minn. Stat. § 256B.056 subds. 4(a), 5c(b)(2) & EPM
            # § 2.4.2.5, for an applicant without a community spouse, admission and
            # discharge months use the 100% FPG community MA-ABD income/spenddown
            # standard without a separate $20 general disregard.
            # Minn. Stat. § 256B.0575 subd. 1(a)(1), 38 C.F.R. § 3.551(i),
            # § 3.501(i)(6) (veterans), & § 3.502(f) (surviving spouses):
            # Minnesota's improved veterans pension deduction is receipt-based for
            # a single veteran/surviving spouse with no spouse or 38 U.S.C. § 101(4)(A)
            # child (not restricted to ICF/IID or state Veterans Homes; ordinary
            # Medicaid nursing-facility reduction is governed by 38 C.F.R. § 3.551(i)
            # with effective-date timing under 38 C.F.R. § 3.501(i)(6) and § 3.502(f)).
            # Candidate: us-mn:medicaid-ltss-improved-va-pension-allowance
            mn_base_pna64 = float(p.mn.medically_needy.personal_needs_allowance)
            mn_imp_va64 = _recover_cents(
                max_(person("mn_medicaid_ltss_improved_va_pension", period), 0)
            )
            mn_has_dep_child = np.zeros(person.count, dtype=bool)
            if np.any(state == states.MN):
                from policyengine_us.variables.household.demographic.person._parent_links import (
                    linked_child_count,
                )

                _mn_m_age, _ = compute_ltss_month_age(
                    person, period, branch_name=branch_name
                )
                # 38 U.S.C. § 101(4)(A)(i)-(iii): VA "child" is unmarried and either
                # < 18, age 18-22 (< 23) pursuing education/training at an approved
                # institution, or permanently incapable of self-support before 18.
                _mn_unmarried = person.marital_unit.nb_persons() == 1
                _mn_enrolled = (
                    np.asarray(
                        person("is_full_time_student", period.this_year), dtype=bool
                    )
                    | np.asarray(
                        person("is_part_time_college_student", period.this_year),
                        dtype=bool,
                    )
                    | np.asarray(
                        person(
                            "medicaid_ltss_is_ssi_regularly_attending_student", period
                        ),
                        dtype=bool,
                    )
                )
                _mn_helpless = np.asarray(
                    person("mn_medicaid_ltss_va_child_incapable_before_age_18", period),
                    dtype=bool,
                )
                _mn_va_child = _mn_unmarried & (
                    (_mn_m_age < 18) | ((_mn_m_age < 23) & _mn_enrolled) | _mn_helpless
                )
                from policyengine_us.variables.household.demographic.person._parent_links import (
                    _parent_indices as _mn_parent_indices,
                    has_parent_ids as _mn_has_parent_ids,
                )

                # 38 U.S.C. § 101(4)(A): only treat a tax-unit dependent as a VA
                # child of the tax-unit head/spouse when the child does NOT already
                # carry explicit parent_1_id/parent_2_id identifying other parents
                # AND is not marked non-child via is_child_of_tax_head=False (e.g.,
                # a 12-year-old dependent niece with unknown parent IDs and
                # own_children_in_household=0 is NOT the veteran's VA child — Batch
                # 13 R15 P1 #5 & R19 P1 #9).
                _mn_child_has_pids = _mn_has_parent_ids(person, period.this_year)
                _mn_is_child_th = np.asarray(
                    person("is_child_of_tax_head", period.this_year), dtype=bool
                )
                _mn_icth_exp = np.zeros(person.count, dtype=bool)
                _mn_sim_c = getattr(person, "simulation", None)
                _mn_icth_h = (
                    person.get_holder("is_child_of_tax_head")
                    if _mn_sim_c is not None
                    else None
                )
                _mn_icth_has_in = _mn_icth_h is not None and any(
                    p_ic.contains(period.this_year)
                    for p_ic in _mn_icth_h.get_input_periods(branch_name=branch_name)
                )
                if _mn_icth_has_in:
                    from policyengine_core import periods as _pe_mn_ic

                    _mn_icth_rec = getattr(_mn_icth_h, "_ltss_set_inputs", None)
                    _mn_icth_bns = {branch_name, "default"}
                    _mn_cur_s = _mn_sim_c
                    _mn_seen_s = set()
                    while _mn_cur_s is not None and id(_mn_cur_s) not in _mn_seen_s:
                        _mn_seen_s.add(id(_mn_cur_s))
                        _mn_icth_bns.add(getattr(_mn_cur_s, "branch_name", "default"))
                        _mn_cur_s = getattr(_mn_cur_s, "parent_branch", None)
                    _mn_icth_rt = isinstance(_mn_icth_rec, (set, frozenset)) and any(
                        _bn_r in _mn_icth_bns
                        and (
                            _p_r == period.this_year or _p_r.contains(period.this_year)
                        )
                        for _bn_r, _p_r in _mn_icth_rec
                    )
                    if _mn_icth_rt:
                        _mn_icth_exp = np.ones(person.count, dtype=bool)
                    else:
                        _sit_ic = getattr(
                            _mn_sim_c, "situation_input", None
                        ) or getattr(_mn_sim_c, "_ltss_builder_input", None)
                        if _sit_ic is None:
                            _anc_ic = getattr(_mn_sim_c, "parent_branch", None)
                            _seen_ic = {id(_mn_sim_c)}
                            while _anc_ic is not None and id(_anc_ic) not in _seen_ic:
                                _seen_ic.add(id(_anc_ic))
                                _cs_ic = getattr(
                                    _anc_ic, "situation_input", None
                                ) or getattr(_anc_ic, "_ltss_builder_input", None)
                                if isinstance(_cs_ic, dict):
                                    _sit_ic = _cs_ic
                                    break
                                _anc_ic = getattr(_anc_ic, "parent_branch", None)
                        if isinstance(_sit_ic, dict) and isinstance(
                            _sit_ic.get("people"), dict
                        ):
                            _pk_ic = list(_sit_ic["people"].keys())
                            if _pk_ic and (person.count % len(_pk_ic)) == 0:
                                _fl_ic = []
                                for _pid_ic in _pk_ic:
                                    _pd_ic = _sit_ic["people"].get(_pid_ic)
                                    _vm_ic = (
                                        _pd_ic.get("is_child_of_tax_head")
                                        if isinstance(_pd_ic, dict)
                                        else None
                                    )
                                    _hit_ic = False
                                    if isinstance(_vm_ic, dict):
                                        for _k_ic, _v_ic in _vm_ic.items():
                                            if _v_ic is None:
                                                continue
                                            try:
                                                if _pe_mn_ic.period(
                                                    str(_k_ic)
                                                ).contains(period.this_year):
                                                    _hit_ic = True
                                                    break
                                            except Exception:
                                                pass
                                    elif _vm_ic is not None:
                                        _hit_ic = True
                                    _fl_ic.append(_hit_ic)
                                _bm_ic = np.asarray(_fl_ic, dtype=bool)
                                if np.any(_bm_ic):
                                    _rep_ic = person.count // len(_pk_ic)
                                    _mn_icth_exp = (
                                        np.tile(_bm_ic, _rep_ic)
                                        if _rep_ic > 1
                                        else _bm_ic
                                    )
                                else:
                                    _mn_icth_exp = np.ones(person.count, dtype=bool)
                            else:
                                _mn_icth_exp = np.ones(person.count, dtype=bool)
                        else:
                            _mn_icth_exp = np.ones(person.count, dtype=bool)
                    _mn_not_th_child = _mn_icth_exp & (~_mn_is_child_th)
                else:
                    _mn_not_th_child = (_mn_m_age < 18) & (~_mn_is_child_th)
                _mn_tu_dep_child = (
                    np.asarray(
                        person("is_tax_unit_dependent", period.this_year), dtype=bool
                    )
                    & _mn_va_child
                    & (~_mn_child_has_pids)
                    & (~_mn_not_th_child)
                )
                _mn_is_tu_parent = np.asarray(
                    person("is_tax_unit_head", period.this_year), dtype=bool
                ) | np.asarray(
                    person("is_tax_unit_spouse", period.this_year), dtype=bool
                )
                # Respect _parent_links.py's person_id contract and 38 U.S.C.
                # § 101(4)(A): do NOT let `own_children_in_household` override the
                # VA child definition when co-resident children are already linked
                # (e.g., a linked healthy 30-year-old with own_children_in_household=1
                # is NOT a qualifying VA child — Batch 13 R14 P1 #5). Only fall back
                # to `own_children_in_household` for unlinked children exceeding the
                # linked co-resident count when either unenumerated children exist
                # outside the household member array or an unlinked co-resident
                # member satisfies `_mn_va_child`.

                _mn_linked_all = linked_child_count(person, period.this_year)
                _mn_own_ch = np.asarray(
                    person("own_children_in_household", period.this_year),
                    dtype=np.float64,
                )
                _mn_unlinked_own = _mn_own_ch > _mn_linked_all
                _mn_unlinked_va_flag = _mn_va_child & (
                    ~_mn_has_parent_ids(person, period.this_year)
                )
                _mn_unlinked_va_other = (
                    person.household.sum(_mn_unlinked_va_flag)
                    - _mn_unlinked_va_flag.astype(np.int64)
                ) > 0
                _mn_other_hh_members = np.maximum(
                    np.asarray(person.household.nb_persons(), dtype=np.int64) - 1, 0
                )
                _mn_own_ch_qual = _mn_unlinked_own & (
                    _mn_unlinked_va_other | (_mn_own_ch > _mn_other_hh_members)
                )
                mn_has_dep_child = (
                    (
                        _mn_is_tu_parent
                        & (person.tax_unit.sum(_mn_tu_dep_child) > 0)
                        & (~_mn_tu_dep_child)
                    )
                    | (
                        linked_child_count(
                            person, period.this_year, children=_mn_va_child
                        )
                        > 0
                    )
                    | _mn_own_ch_qual
                )

                _tu_p1_idx, _tu_p2_idx = _mn_parent_indices(
                    person, period.this_year, person.tax_unit
                )
                for _tu_pidx in (_tu_p1_idx, _tu_p2_idx):
                    _tu_valid = _mn_va_child & (_tu_pidx >= 0)
                    if np.any(_tu_valid):
                        mn_has_dep_child[_tu_pidx[_tu_valid]] = True
                _hh_p1_idx, _hh_p2_idx = _mn_parent_indices(
                    person, period.this_year, person.household
                )
                _mn_pid = np.asarray(
                    person("person_id", period.this_year), dtype=np.int64
                )
                _mn_p1 = np.asarray(
                    person("parent_1_id", period.this_year), dtype=np.int64
                )
                _mn_p2 = np.asarray(
                    person("parent_2_id", period.this_year), dtype=np.int64
                )
                _pid_counts = {}
                for _pv in _mn_pid:
                    _pvi = int(_pv)
                    if _pvi != 0:
                        _pid_counts[_pvi] = _pid_counts.get(_pvi, 0) + 1
                _mn_unres_parent_ids = set()
                for _ci_mn in np.flatnonzero(_mn_va_child):
                    if _hh_p1_idx[_ci_mn] < 0 and _tu_p1_idx[_ci_mn] < 0:
                        _v1 = int(_mn_p1[_ci_mn])
                        if _v1 != 0 and _pid_counts.get(_v1, 0) == 1:
                            _mn_unres_parent_ids.add(_v1)
                    if _hh_p2_idx[_ci_mn] < 0 and _tu_p2_idx[_ci_mn] < 0:
                        _v2 = int(_mn_p2[_ci_mn])
                        if _v2 != 0 and _pid_counts.get(_v2, 0) == 1:
                            _mn_unres_parent_ids.add(_v2)
                if _mn_unres_parent_ids:
                    for _pi_mn in range(person.count):
                        if int(_mn_pid[_pi_mn]) in _mn_unres_parent_ids:
                            mn_has_dep_child[_pi_mn] = True
            mn_no_sp_or_dep = (
                (
                    ~np.asarray(
                        person("medicaid_ltss_has_community_spouse", period), dtype=bool
                    )
                )
                & (person.marital_unit.nb_persons() == 1)
                & (
                    np.asarray(
                        person("mn_medicaid_ltss_family_allowance", period),
                        dtype=np.float64,
                    )
                    <= 0.0
                )
                & (~mn_has_dep_child)
            )
            # Minn. Stat. § 256B.35, subd. 1(c)-(d): court-ordered spousal
            # maintenance garnishment (and collection fees) is uncapped, while
            # child-support garnishment is capped at $250/month and applies only
            # to the extent not already deducted as a monthly child allowance
            # under § 256B.0575, subd. 1(a)(5). Because § 256B.35 subd. 1(c)-(d)
            # increases the § 256B.35 personal needs allowance itself, add
            # mn_garnished64 BEFORE the § 256B.0575 subd. 1(a)(1) max(PNA, VA)
            # comparison (Batch 13 R11 P1 #8).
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
            mn_statutory_pna64 = mn_base_pna64 + mn_garnished64
            mn_pna64 = np.where(
                mn_no_sp_or_dep,
                np.maximum(mn_statutory_pna64, mn_imp_va64),
                mn_statutory_pna64,
            )
            mn_is_disabled = np.zeros(person.count, dtype=bool)
            if np.any(state == states.MN):
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_financial_pathway import (
                    ssdi_active_in_period,
                )

                mn_ssi_dis_explicit = np.asarray(
                    person(
                        "medicaid_ltss_is_ssi_disabled_explicit_marker",
                        period.this_year,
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
                + cur_mn_exp64
            )
            mn_is_admit_or_discharge = (
                np.asarray(
                    person("medicaid_ltss_is_month_of_institutional_admission", period),
                    dtype=bool,
                )
                | np.asarray(
                    person(
                        "mn_medicaid_ltss_is_month_of_institutional_discharge", period
                    ),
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
                        mu_groups_mn.setdefault(int(mu_ids_mn[idx_mn]), []).append(
                            idx_mn
                        )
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
                                float(
                                    cur_wi_gross_ci[j]
                                    - mn_pna64[j]
                                    - mn_non_pers_ded64[j]
                                ),
                                0.0,
                            )
                            if j == cand_i:
                                with_hma_c = max(
                                    float(
                                        cur_wi_gross_ci[j]
                                        - (mn_pna64[j] + mn_hma_amt)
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
                                if round(no_hma_c, 6) <= round(
                                    float(wv_proj_coc64[j]), 6
                                ):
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
            # disregard, applying SSI exclusions for interest/dividends on countable
            # resources (42 U.S.C. § 1382a(b)(23); MN EPM § 2.3.3.3.2.1 — capped at
            # interest/dividends actually included in annual gross unearned income
            # when no monthly gross report was supplied), irregular earned income
            # ($30/quarter under 20 CFR § 416.1112(c)(2)), student earned-income
            # exclusion (20 CFR § 416.1112(c)(3)), and claimant-qualified IRWE/BWE
            # (20 CFR § 416.1112(c)(6),(8); MN EPM § 2.3.3.3.2.2).
            _mn_rep_gu = np.asarray(
                person("medicaid_ltss_reported_gross_unearned_income", period),
                dtype=np.float64,
            )
            _mn_ov_gu = np.asarray(
                person("medicaid_ltss_gross_unearned_income_override", period),
                dtype=np.float64,
            )
            _mn_gu_ann_path = (_mn_rep_gu == -1.0) & (_mn_ov_gu < 0.0)
            _mn_ann_id_cap64 = (
                _recover_cents(max_(person("interest_income", period.this_year), 0))
                + _recover_cents(max_(person("dividend_income", period.this_year), 0))
            ) / float(MONTHS_IN_YEAR)
            _mn_cnt_id64 = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_countable_interest_and_dividend_income",
                        period,
                    ),
                    0,
                )
            )
            _mn_raw_int_div_excl64 = np.maximum(
                _recover_cents(max_(person("medicaid_ltss_interest_income", period), 0))
                + _recover_cents(
                    max_(person("medicaid_ltss_dividend_income", period), 0)
                )
                - _mn_cnt_id64,
                0.0,
            )
            mn_comm_int_div64 = np.where(
                ~cur_b11_ov_active,
                np.where(
                    _mn_gu_ann_path,
                    np.minimum(
                        _mn_raw_int_div_excl64,
                        np.maximum(_mn_ann_id_cap64 - _mn_cnt_id64, 0.0),
                    ),
                    _mn_raw_int_div_excl64,
                ),
                0.0,
            )
            # 42 U.S.C. § 1382a(b)(3)(A), SSA POMS SI 00810.410, & Minn. Stat.
            # § 256B.056 subd. 1a: apply the federal $60/calendar-quarter
            # infrequent/irregular unearned income exclusion in MN transition-month
            # (community MA-ABD) budgeting AFTER coordinating excluded interest/
            # dividends and other unearned exclusions so overlapping receipts are
            # never double-deducted or allowed to consume the quarterly cap early.
            mn_comm_irreg_u64 = np.zeros(person.count, dtype=np.float64)
            if np.any(state == states.MN):

                def _mn_comm_int_div_at(p_chk):
                    _r_gu = np.asarray(
                        person("medicaid_ltss_reported_gross_unearned_income", p_chk),
                        dtype=np.float64,
                    )
                    _o_gu = np.asarray(
                        person("medicaid_ltss_gross_unearned_income_override", p_chk),
                        dtype=np.float64,
                    )
                    _ann_p = (_r_gu == -1.0) & (_o_gu < 0.0)
                    _ann_cap = (
                        _recover_cents(
                            max_(person("interest_income", p_chk.this_year), 0)
                        )
                        + _recover_cents(
                            max_(person("dividend_income", p_chk.this_year), 0)
                        )
                    ) / float(MONTHS_IN_YEAR)
                    _cnt_id = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_countable_interest_and_dividend_income",
                                p_chk,
                            ),
                            0,
                        )
                    )
                    _raw_id = np.maximum(
                        _recover_cents(
                            max_(person("medicaid_ltss_interest_income", p_chk), 0)
                        )
                        + _recover_cents(
                            max_(person("medicaid_ltss_dividend_income", p_chk), 0)
                        )
                        - _cnt_id,
                        0.0,
                    )
                    return np.where(
                        _ann_p,
                        np.minimum(_raw_id, np.maximum(_ann_cap - _cnt_id, 0.0)),
                        _raw_id,
                    )

                def _mn_net_irreg_u_at(p_chk, int_div_v):
                    _raw_iu = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_infrequent_or_irregular_unearned_income",
                                p_chk,
                            ),
                            0,
                        )
                    )
                    _raw_ovl = _recover_cents(
                        person(
                            "medicaid_ltss_infrequent_unearned_overlapping_interest_and_dividends",
                            p_chk,
                        )
                    )
                    _int_ovl = np.where(
                        _raw_ovl >= 0.0, np.minimum(_raw_ovl, int_div_v), int_div_v
                    )
                    # Minn. Stat. § 256B.056 & 20 C.F.R. § 416.1124(c)(2), (6):
                    # include state/local needs-based assistance (which MN excludes)
                    # in the overlap guard, and omit VA Aid & Attendance (which MN
                    # counts rather than excludes) so qualifying irregular VA
                    # payments are not wrongly stripped of the $60/qtr exclusion.
                    _other_u_excl = (
                        _recover_cents(
                            max_(person("medicaid_ltss_ssi_income", p_chk), 0)
                        )
                        + _recover_cents(
                            max_(person("medicaid_ltss_excluded_non_income", p_chk), 0)
                        )
                        + _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_state_local_needs_based_assistance",
                                    p_chk,
                                ),
                                0,
                            )
                        )
                        + (
                            _recover_cents(
                                max_(
                                    person(
                                        "mn_medicaid_ltss_rsdi_cola_disregard", p_chk
                                    ),
                                    0,
                                )
                            )
                            if p_chk.start.month <= 6
                            else 0.0
                        )
                    )
                    _raw_oth = _recover_cents(
                        person(
                            "medicaid_ltss_infrequent_unearned_overlapping_other_exclusions",
                            p_chk,
                        )
                    )
                    _oth_ovl = np.where(
                        _raw_oth >= 0.0,
                        np.minimum(_raw_oth, _other_u_excl),
                        _other_u_excl,
                    )
                    return np.maximum(
                        _raw_iu - np.minimum(_raw_iu, _int_ovl + _oth_ovl), 0.0
                    )

                _mn_q_start = ((period.start.month - 1) // 3) * 3 + 1
                _mn_qu_used = np.zeros(person.count, dtype=np.float64)
                for _mn_qm in range(_mn_q_start, period.start.month):
                    _mn_qp = period.offset(_mn_qm - period.start.month, "month")
                    _mn_qu_cap = float(
                        parameters(
                            _mn_qp
                        ).gov.ssa.ssi.income.exclusions.infrequent_or_irregular.unearned_quarterly_cap
                    )
                    _mn_qu_net = _mn_net_irreg_u_at(_mn_qp, _mn_comm_int_div_at(_mn_qp))
                    _mn_qu_used = _mn_qu_used + np.minimum(
                        _mn_qu_net, np.maximum(_mn_qu_cap - _mn_qu_used, 0.0)
                    )
                _mn_cur_qu_cap = float(
                    parameters(
                        period
                    ).gov.ssa.ssi.income.exclusions.infrequent_or_irregular.unearned_quarterly_cap
                )
                _mn_cur_qu_net = _mn_net_irreg_u_at(period, mn_comm_int_div64)
                mn_comm_irreg_u64 = np.where(
                    ~cur_b11_ov_active,
                    np.minimum(
                        _mn_cur_qu_net,
                        np.maximum(_mn_cur_qu_cap - _mn_qu_used, 0.0),
                    ),
                    0.0,
                )
            mn_comm_unearned64 = np.maximum(
                cur_wi_gross_ci
                - cur_mn_earned64
                - mn_ssi_excl64
                - mn_rsdi_cola64
                - mn_comm_int_div64
                - mn_comm_irreg_u64,
                0.0,
            )
            mn_comm_irwe64 = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_excluded_impairment_related_work_expenses",
                        period,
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
                    person(
                        "medicaid_ltss_received_blind_payments_before_age_65", period
                    ),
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
            # 20 CFR § 416.1112(c)(2): $30/quarter irregular/infrequent earned
            # income exclusion in MN transition months (tracking prior quarter use).
            mn_comm_infreq_e64 = np.zeros(person.count, dtype=np.float64)
            if np.any(
                (state == states.MN) & mn_is_admit_or_discharge & ~cur_b11_ov_active
            ):
                _mn_q_start = ((period.start.month - 1) // 3) * 3 + 1
                _mn_qe_used = np.zeros(person.count, dtype=np.float64)
                for _mn_qm in range(_mn_q_start, period.start.month):
                    _mn_qp = period.offset(_mn_qm - period.start.month, "month")
                    _mn_qe_cap_p = float(
                        parameters(
                            _mn_qp
                        ).gov.ssa.ssi.income.exclusions.infrequent_or_irregular.earned_quarterly_cap
                    )
                    _mn_qe_c = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_infrequent_or_irregular_earned_income",
                                _mn_qp,
                            ),
                            0,
                        )
                    )
                    _mn_qe_used = _mn_qe_used + np.minimum(
                        _mn_qe_c, np.maximum(_mn_qe_cap_p - _mn_qe_used, 0.0)
                    )
                _mn_qe_cap_cur = float(
                    parameters(
                        period
                    ).gov.ssa.ssi.income.exclusions.infrequent_or_irregular.earned_quarterly_cap
                )
                _mn_qe_cur = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_infrequent_or_irregular_earned_income",
                            period,
                        ),
                        0,
                    )
                )
                mn_comm_infreq_e64 = np.minimum(
                    np.minimum(
                        _mn_qe_cur, np.maximum(_mn_qe_cap_cur - _mn_qe_used, 0.0)
                    ),
                    cur_mn_earned64,
                )
            mn_comm_earned_after_stu64 = np.maximum(
                cur_mn_earned64 - mn_comm_infreq_e64 - cur_mn_student_excl64, 0.0
            )
            mn_comm_earned_net64 = np.maximum(
                0.5
                * np.maximum(mn_comm_earned_after_stu64 - 65.0 - mn_comm_irwe64, 0.0)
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
            mo_pna64 = (
                float(p.mo.medically_needy.personal_needs_allowance) + mo_cs_pna64
            )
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
                person(
                    "mo_medicaid_ltss_entered_facility_after_first_of_month", period
                ),
                dtype=bool,
            )
            # Mo. Rev. Stat. § 208.152.11 & MO DSS § 0815.030.05: exclude (a) all
            # earned income of individuals certified eligible for extended
            # employment at a sheltered workshop under ch. 178 (whether earned at
            # the workshop or another employer), (b) tagged sheltered-workshop
            # wages, and (c) institutional subminimum patient-worker wages under
            # FLSA § 14(c) / 29 C.F.R. Part 525 (cited as 29 CFR 529 in MO DSS
            # Manual § 0815.030.05).
            mo_cert_sw_elig = np.asarray(
                person(
                    "mo_medicaid_ltss_is_certified_sheltered_workshop_eligible", period
                ),
                dtype=bool,
            )
            mo_pat_worker64 = _recover_cents(
                max_(
                    person(
                        "mo_medicaid_ltss_patient_worker_subminimum_earnings", period
                    ),
                    0,
                )
            )
            mo_sheltered64 = np.where(
                ~cur_b11_ov_active,
                np.where(
                    mo_cert_sw_elig,
                    cur_mn_earned64,
                    np.minimum(
                        _recover_cents(
                            max_(
                                person(
                                    "mo_medicaid_ltss_sheltered_workshop_earnings",
                                    period,
                                ),
                                0,
                            )
                        )
                        + mo_pat_worker64,
                        cur_mn_earned64,
                    ),
                ),
                0.0,
            )
            mo_surplus64 = np.where(
                mo_midmonth_entry,
                0.0,
                np.maximum(
                    cur_wi_gross_ci
                    - mo_ssi_excl64
                    - mo_sheltered64
                    - mo_pna64
                    - mo_csma64
                    - mo_fam64
                    - cur_mn_exp64,
                    0.0,
                ),
            )
            # 42 C.F.R. § 435.926, CMS SHO 25-001 (superseding SHO 23-004), Approved
            # SPA MO-24-0001 § B.1 (p. 8), & MO DSS MHABD Manual § 0815.030.20
            # (Continuous Eligibility for Children): for eligible institutional
            # enrollees under age 19 (and through the end of the 19th-birthday
            # month), an income increase cannot raise the child's vendor surplus
            # during their 12-month continuous eligibility period (decreases still
            # take effect).
            mo_cec_age_ok = _mo_cec_age_eligible(
                person, period, branch_name=branch_name
            )
            mo_cec_child = (
                (state == states.MO)
                & (setting == settings.INSTITUTIONAL)
                & mo_cec_age_ok
                & (~mo_midmonth_entry)
            )
            if np.any(mo_cec_child):
                mo_cec_cap_raw = person(
                    "mo_medicaid_ltss_continuous_eligibility_surplus_cap", period
                )
                mo_explicit_cec_cap64 = np.where(
                    np.asarray(mo_cec_cap_raw, dtype=np.float64) >= 0.0,
                    _recover_cents(mo_cec_cap_raw),
                    np.inf,
                )
                sim_mo_ce = getattr(person, "simulation", None)
                set_h_mo = (
                    person.get_holder("medicaid_ltss_setting")
                    if sim_mo_ce is not None
                    else None
                )
                set_in_ps_mo = (
                    set(set_h_mo.get_input_periods(branch_name=branch_name))
                    if set_h_mo is not None
                    else set()
                )
                min_set_p_mo = min(set_in_ps_mo) if set_in_ps_mo else None
                # 42 C.F.R. § 435.926(b)-(d): anchor the 12-month continuous
                # eligibility clock at the child's FIRST QUALIFYING enrollment
                # month (including qualifying midmonth admissions, while excluding
                # months failing resources or nursing-facility home equity),
                # freezing surplus (and reflecting decreases) across months 1..11
                # of each 12-month CEC period and resetting at month 12 renewal.
                cec_spell_len = np.zeros(person.count, dtype=np.int64)
                still_len_mo = mo_cec_child.copy()
                # Walk back across the entire continuous Missouri institutional stay
                # (bounded by actual setting history min_set_p_mo, never truncating
                # at 60 months and requiring state == MO in every prior month per
                # Approved SPA MO-24-0001 p. 8).
                _max_walk_mo = 240
                if min_set_p_mo is not None:
                    _span_mo = (
                        (period.start.year - min_set_p_mo.start.year) * 12
                        + (period.start.month - min_set_p_mo.start.month)
                        + 1
                    )
                    _max_walk_mo = max(1, min(int(_span_mo), 240))
                for _len_off in range(1, _max_walk_mo + 1):
                    if not np.any(still_len_mo):
                        break
                    _p_len = period.offset(-_len_off, "month")
                    if min_set_p_mo is not None and _p_len < min_set_p_mo:
                        break
                    _st_len = person.household("state_code", _p_len)
                    _s_len = person("medicaid_ltss_setting", _p_len)
                    _in_l = (
                        still_len_mo
                        & (_st_len == states.MO)
                        & (_s_len == settings.INSTITUTIONAL)
                    )
                    cec_spell_len = np.where(_in_l, _len_off, cec_spell_len)
                    still_len_mo = _in_l
                max_len_mo = int(np.max(cec_spell_len)) if person.count > 0 else 0
                # Track active 12-month CEC window forward from earliest spell month
                # through period - 1: cec_rem_mo counts remaining protected months
                # after the current step (11 in enrollment month -> 1 in month 11
                # -> 0 at month 12 renewal).
                cec_rem_mo = np.zeros(person.count, dtype=np.int64)
                cec_win_cap64 = np.full(person.count, np.inf, dtype=np.float64)
                _mmmna_v_mo = (
                    sim_mo_ce.tax_benefit_system.variables.get("medicaid_ltss_mmmna")
                    if sim_mo_ce is not None
                    else None
                )
                for _mo_off in range(max_len_mo, 0, -1):
                    _step_active = mo_cec_child & (cec_spell_len >= _mo_off)
                    if not np.any(_step_active):
                        continue
                    _p_mo = period.offset(-_mo_off, "month")
                    _in_existing_win = _step_active & (cec_rem_mo > 0)
                    if _p_mo.start.year < 2024:
                        # CMS SHO 25-001 p. 8 (Batch 13 R16 P1 #8): Children already
                        # enrolled on Jan 1, 2024 retain CE for the remainder of
                        # their current 12-month eligibility period, while any
                        # pre-2024 ineligible month resets the window to 0.
                        _pre_q_mo, _p_mo_surplus, _prev_mid = (
                            _mo_pre2026_month_qual_and_surplus(
                                person, _p_mo, parameters, branch_name=branch_name
                            )
                        )
                        _unw_pre_mo = np.asarray(
                            person(
                                "mo_medicaid_ltss_pre_2024_unwinding_enrolled", _p_mo
                            ),
                            dtype=bool,
                        )
                        _keep_pre = _in_existing_win & (_pre_q_mo | _unw_pre_mo)
                        # Batch 13 R19 P1 #8 (CMS SHO 25-001 p. 8): Pre-2024
                        # unwinding enrollment keeps an existing eligibility window
                        # alive, but never opens a new 12-month CEC period without a
                        # qualifying determination/renewal (`_pre_q_mo`).
                        _open_pre = _step_active & (~_in_existing_win) & _pre_q_mo
                        _in_win_update = (
                            _keep_pre & (~_prev_mid) & np.isfinite(_p_mo_surplus)
                        )
                        _updated_win_cap = np.where(
                            _in_win_update,
                            np.minimum(cec_win_cap64, _p_mo_surplus),
                            cec_win_cap64,
                        )
                        cec_win_cap64 = np.where(
                            _keep_pre,
                            np.where(cec_rem_mo > 1, _updated_win_cap, np.inf),
                            np.where(_open_pre, _p_mo_surplus, np.inf),
                        )
                        cec_rem_mo = np.where(
                            _keep_pre,
                            cec_rem_mo - 1,
                            np.where(_open_pre, 11, 0),
                        )
                        continue
                    if _p_mo.start.year < 2026:
                        _pre_q_mo, _p_mo_surplus, _prev_mid = (
                            _mo_pre2026_month_qual_and_surplus(
                                person, _p_mo, parameters, branch_name=branch_name
                            )
                        )
                        _prev_elig_new = _step_active & (~_in_existing_win) & _pre_q_mo
                        _in_win_update = (
                            _in_existing_win & (~_prev_mid) & np.isfinite(_p_mo_surplus)
                        )
                        _updated_win_cap = np.where(
                            _in_win_update,
                            np.minimum(cec_win_cap64, _p_mo_surplus),
                            cec_win_cap64,
                        )
                        cec_win_cap64 = np.where(
                            _in_existing_win,
                            np.where(cec_rem_mo > 1, _updated_win_cap, np.inf),
                            np.where(_prev_elig_new, _p_mo_surplus, np.inf),
                        )
                        cec_rem_mo = np.where(
                            _in_existing_win,
                            cec_rem_mo - 1,
                            np.where(_prev_elig_new, 11, 0),
                        )
                        continue
                    _prev_pw = person("medicaid_ltss_financial_pathway", _p_mo)
                    _prev_age, _ = compute_ltss_month_age(
                        person,
                        _p_mo,
                        branch_name=branch_name,
                        calendar_month_attainment=True,
                    )
                    _prev_mid = np.asarray(
                        person(
                            "mo_medicaid_ltss_entered_facility_after_first_of_month",
                            _p_mo,
                        ),
                        dtype=bool,
                    )
                    _prev_res_ok = np.asarray(
                        person("medicaid_ltss_csra_resource_eligible", _p_mo),
                        dtype=bool,
                    )
                    _prev_he_ok = np.asarray(
                        person("medicaid_ltss_home_equity_eligible", _p_mo),
                        dtype=bool,
                    )
                    _prev_cand = (
                        _step_active
                        & (_prev_pw == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
                        & (_prev_age < 19)
                        & _prev_res_ok
                        & _prev_he_ok
                    )
                    _in_win_update = (
                        _in_existing_win
                        & (_prev_pw == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
                        & (_prev_age < 19)
                        & (~_prev_mid)
                    )
                    _need_eval = (_prev_cand & (~_in_existing_win)) | _in_win_update
                    _prev_elig_new = np.zeros(person.count, dtype=bool)
                    _p_mo_surplus = np.full(person.count, np.inf, dtype=np.float64)
                    if np.any(_need_eval):
                        (
                            _,
                            _,
                            _p_coc64,
                            _p_exp64,
                            _p_gross64,
                            _p_earned64,
                            _,
                            _,
                            _p_ov_act,
                            _,
                            _,
                            _,
                            _,
                            _,
                        ) = _abd_mn_month_balance_b9(_p_mo, return_b11_details=True)
                        _p_mo_p_fin = parameters(
                            _p_mo
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial
                        _p_mo_pna = float(
                            _p_mo_p_fin.mo.medically_needy.personal_needs_allowance
                        ) + _recover_cents(
                            max_(
                                person(
                                    "mo_medicaid_ltss_child_support_pna_increase", _p_mo
                                ),
                                0,
                            )
                        )
                        _p_mo_fam = _recover_cents(
                            max_(person("mo_medicaid_ltss_family_allowance", _p_mo), 0)
                        )
                        # Reconstruct prior-month community-spouse allotment (MO DSS
                        # § 0815.030.10.10) honoring medicaid_ltss_mmmna abolition,
                        # neutralization, expiration, or replacement formula reform
                        # at _p_mo.
                        _p_has_cs = np.asarray(
                            person("medicaid_ltss_has_community_spouse", _p_mo),
                            dtype=bool,
                        )
                        _p_mo_csma = np.zeros(person.count, dtype=np.float64)
                        if np.any(_need_eval & _p_has_cs):
                            _mmmna_ab = False
                            if _mmmna_v_mo is not None:
                                if getattr(_mmmna_v_mo, "is_neutralized", False):
                                    _mmmna_ab = True
                                elif (
                                    getattr(_mmmna_v_mo, "end", None) is not None
                                    and _p_mo.start.date > _mmmna_v_mo.end
                                ):
                                    _mmmna_ab = True
                            if not _mmmna_ab:
                                try:
                                    if bool(
                                        parameters(
                                            _p_mo
                                        ).gov.abolitions.medicaid_ltss_mmmna
                                    ):
                                        _mmmna_ab = True
                                except Exception:
                                    pass
                            _p_mmmna_ref = (
                                eval_reformed_sparse_var_core(
                                    person,
                                    _p_mo,
                                    parameters,
                                    "medicaid_ltss_mmmna",
                                    branch_name=branch_name,
                                )
                                if not _mmmna_ab
                                else None
                            )
                            if _mmmna_ab:
                                _p_mmmna64 = np.zeros(person.count, dtype=np.float64)
                            elif _p_mmmna_ref is not None:
                                _p_mmmna64 = np.maximum(
                                    np.asarray(_p_mmmna_ref, dtype=np.float64), 0.0
                                )
                            else:
                                _p_min_m = float(_p_mo_p_fin.federal.mmmna.minimum)
                                _p_sh_r = float(
                                    _p_mo_p_fin.federal.mmmna.shelter_threshold_rate
                                )
                                _p_max_m = float(_p_mo_p_fin.federal.mmmna.maximum)
                                _p_sh64 = _recover_cents(
                                    max_(
                                        person(
                                            "medicaid_ltss_community_spouse_shelter_expenses",
                                            _p_mo,
                                        ),
                                        0,
                                    )
                                )
                                _p_mmmna64 = np.minimum(
                                    _p_min_m
                                    + np.maximum(_p_sh64 - _p_min_m * _p_sh_r, 0.0),
                                    _p_max_m,
                                )
                                _p_m_ov = person("medicaid_ltss_mmmna_override", _p_mo)
                                _p_mmmna64 = np.where(
                                    _p_m_ov >= 0,
                                    _recover_cents(max_(_p_m_ov, 0)),
                                    _p_mmmna64,
                                )
                            _p_cs_inc = _recover_cents(
                                person(
                                    "medicaid_ltss_community_spouse_countable_income",
                                    _p_mo,
                                )
                            )
                            _p_csma_calc = np.where(
                                _p_has_cs & (_p_cs_inc >= 0.0),
                                np.maximum(_p_mmmna64 - _p_cs_inc, 0.0),
                                0.0,
                            )
                            _p_made_av = _recover_cents(
                                person(
                                    "medicaid_ltss_income_made_available_to_spouse",
                                    _p_mo,
                                )
                            )
                            _p_court = _recover_cents(
                                max_(
                                    person(
                                        "mo_medicaid_ltss_court_ordered_spousal_support",
                                        _p_mo,
                                    ),
                                    0,
                                )
                            )
                            _p_mo_csma = np.where(
                                _p_has_cs & (_p_made_av >= 0.0),
                                np.minimum(
                                    np.maximum(_p_csma_calc, _p_court),
                                    np.maximum(_p_made_av, 0.0),
                                ),
                                np.where(_p_has_cs & (_p_court > 0.0), _p_court, 0.0),
                            )
                        _p_mo_ssi = np.where(
                            ~_p_ov_act,
                            np.minimum(
                                _recover_cents(
                                    max_(person("medicaid_ltss_ssi_income", _p_mo), 0)
                                ),
                                _p_gross64,
                            ),
                            0.0,
                        )
                        _p_mo_cert_sw = np.asarray(
                            person(
                                "mo_medicaid_ltss_is_certified_sheltered_workshop_eligible",
                                _p_mo,
                            ),
                            dtype=bool,
                        )
                        _p_mo_pat_w = _recover_cents(
                            max_(
                                person(
                                    "mo_medicaid_ltss_patient_worker_subminimum_earnings",
                                    _p_mo,
                                ),
                                0,
                            )
                        )
                        _p_mo_shelt = np.where(
                            ~_p_ov_act,
                            np.where(
                                _p_mo_cert_sw,
                                _p_earned64,
                                np.minimum(
                                    _recover_cents(
                                        max_(
                                            person(
                                                "mo_medicaid_ltss_sheltered_workshop_earnings",
                                                _p_mo,
                                            ),
                                            0,
                                        )
                                    )
                                    + _p_mo_pat_w,
                                    _p_earned64,
                                ),
                            ),
                            0.0,
                        )
                        _p_mo_surplus = np.maximum(
                            _p_gross64
                            - _p_mo_ssi
                            - _p_mo_shelt
                            - _p_mo_pna
                            - _p_mo_csma
                            - _p_mo_fam
                            - _p_exp64,
                            0.0,
                        )
                        # Honor any verified explicit surplus ceiling entered in
                        # _p_mo so an approved downward surplus decrease persists
                        # through the remaining months of the 12-month CEC window
                        # (MO DSS § 0815.030.20; Batch 13 R11 P1 #15).
                        _p_exp_cec_raw = person(
                            "mo_medicaid_ltss_continuous_eligibility_surplus_cap", _p_mo
                        )
                        _p_mo_surplus = np.where(
                            np.asarray(_p_exp_cec_raw, dtype=np.float64) >= 0.0,
                            np.minimum(_p_mo_surplus, _recover_cents(_p_exp_cec_raw)),
                            _p_mo_surplus,
                        )
                        _prev_hosp_mo = np.asarray(
                            person("medicaid_ltss_is_hospital_inpatient", _p_mo),
                            dtype=bool,
                        )
                        _p_mo_coc = np.where(_prev_hosp_mo, 0.0, _p_coc64)
                        _p_eff_surplus_for_elig = np.where(
                            _prev_mid, 0.0, _p_mo_surplus
                        )
                        _prev_elig_new = (
                            _prev_cand
                            & (~_in_existing_win)
                            & (
                                np.round(_p_eff_surplus_for_elig, 6)
                                <= np.round(_p_mo_coc, 6)
                            )
                        )
                    # Advance active CEC windows by 1 month (lowering the frozen
                    # surplus ceiling whenever a qualifying decrease occurs during
                    # the active protection window per MO DSS § 0815.030.20); start
                    # a new 12-month window (11 remaining months after enrollment
                    # month, including qualifying midmonth admissions) on newly
                    # qualifying months.
                    _updated_win_cap = np.where(
                        _in_win_update,
                        np.minimum(cec_win_cap64, _p_mo_surplus),
                        cec_win_cap64,
                    )
                    cec_win_cap64 = np.where(
                        _in_existing_win,
                        np.where(cec_rem_mo > 1, _updated_win_cap, np.inf),
                        np.where(_prev_elig_new, _p_mo_surplus, np.inf),
                    )
                    cec_rem_mo = np.where(
                        _in_existing_win,
                        cec_rem_mo - 1,
                        np.where(_prev_elig_new, 11, 0),
                    )
                mo_hist_cec_cap64 = np.where(cec_rem_mo > 0, cec_win_cap64, np.inf)
                mo_cec_cap64 = np.minimum(mo_explicit_cec_cap64, mo_hist_cec_cap64)
                mo_surplus64 = np.where(
                    mo_cec_child & np.isfinite(mo_cec_cap64),
                    np.minimum(mo_surplus64, mo_cec_cap64),
                    mo_surplus64,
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
                        person("medicaid_ltss_incurred_facility_care_expenses", period),
                        0,
                    ),
                    person(
                        "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                        period,
                    ),
                )
                il_fac_offset64 = np.where(
                    il_inc_fac64 > 0.0, il_inc_fac64, il_proj_rate64
                )
                il_excess64, il_is_couple = compute_il_spenddown_excess64(
                    person, period, parameters
                )
                il_offset64 = np.where(
                    il_is_couple,
                    person.marital_unit.sum(il_fac_offset64)
                    + person.marital_unit.sum(cur_mn_exp64),
                    il_fac_offset64 + cur_mn_exp64,
                )
                # 42 C.F.R. § 435.831(f)(6) & 89 Ill. Adm. Code § 120.60(c)(3):
                # unpaid qualifying medical bills in excess of the immediately
                # preceding month's satisfied income spenddown carry forward into
                # the next month's income spenddown.
                sim_il_inc = getattr(person, "simulation", None)
                if sim_il_inc is not None:
                    bn_il_inc = getattr(sim_il_inc, "branch_name", "default")
                    exp_h_ili = person.get_holder(
                        "medicaid_ltss_medically_needy_expenses"
                    )
                    exp_ps_ili = (
                        set(exp_h_ili.get_input_periods(branch_name=bn_il_inc))
                        if exp_h_ili is not None
                        else set()
                    )
                    p_prev_il = period.offset(-1, "month")
                    if p_prev_il in exp_ps_ili:
                        prev_set_il = person("medicaid_ltss_setting", p_prev_il)
                        prev_active_il = (state == states.IL) & (
                            prev_set_il == settings.INSTITUTIONAL
                        )
                        if np.any(prev_active_il):
                            prev_mn_il = _with_residual64(
                                max_(
                                    person(
                                        "medicaid_ltss_medically_needy_expenses",
                                        p_prev_il,
                                    ),
                                    0,
                                ),
                                person(
                                    "medicaid_ltss_medically_needy_expenses_precision_residual",
                                    p_prev_il,
                                ),
                            )
                            prev_inc_fac_il = _with_residual64(
                                max_(
                                    person(
                                        "medicaid_ltss_incurred_facility_care_expenses",
                                        p_prev_il,
                                    ),
                                    0,
                                ),
                                person(
                                    "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                                    p_prev_il,
                                ),
                            )
                            prev_ex_il, prev_cpl_il = compute_il_spenddown_excess64(
                                person, p_prev_il, parameters
                            )
                            prev_bills_il = np.where(
                                prev_cpl_il,
                                person.marital_unit.sum(prev_mn_il + prev_inc_fac_il),
                                prev_mn_il + prev_inc_fac_il,
                            )
                            il_carry_prev = np.where(
                                prev_active_il
                                & (
                                    np.round(prev_bills_il, 6)
                                    >= np.round(prev_ex_il, 6)
                                ),
                                np.maximum(prev_bills_il - prev_ex_il, 0.0),
                                0.0,
                            )
                            il_offset64 = il_offset64 + il_carry_prev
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
                _nh_sit_ppl = (
                    _nh_sit.get("people", {}) if isinstance(_nh_sit, dict) else {}
                )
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
                    sit_axes = (
                        _nh_sit.get("axes") if isinstance(_nh_sit, dict) else None
                    )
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
                                    raw_seqs
                                    if isinstance(raw_seqs, tuple)
                                    else (raw_seqs,)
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
                        max_(
                            person("nh_medicaid_ltss_monthly_facility_rate", tp_obj), 0
                        )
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
                            max_(
                                person("nh_medicaid_ltss_monthly_facility_rate", p_i), 0
                            )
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
                                if np.any(mk_a):
                                    has_agg = has_agg | mk_a
                                else:
                                    has_agg = np.ones(person.count, dtype=bool)
                    _rep_u_h = (
                        person.get_holder(
                            "medicaid_ltss_reported_gross_unearned_income"
                        )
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
                    from policyengine_us.tools.ltss_mn_inputs import (
                        CARRY_FORWARD_VAR_BITS as _NH_IE_CF_BITS,
                        CARRY_SYNTH_BITMASK_VAR as _NH_IE_CF_VAR,
                    )

                    _nh_ie_bm = np.asarray(
                        person(_NH_IE_CF_VAR, tp_obj), dtype=np.int64
                    )
                    _nh_ie_u_synth = (
                        _nh_ie_bm
                        & _NH_IE_CF_BITS["medicaid_ltss_reported_gross_unearned_income"]
                    ) != 0
                    _nh_ie_e_synth = (
                        _nh_ie_bm
                        & _NH_IE_CF_BITS["medicaid_ltss_reported_gross_earned_income"]
                    ) != 0
                    has_u = (
                        has_agg
                        | (
                            _rep_u_in
                            & (~_nh_ie_u_synth)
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
                                    "medicaid_ltss_gross_unearned_income_override",
                                    tp_obj,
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
                            & (~_nh_ie_e_synth)
                            & (
                                np.asarray(
                                    person(
                                        "medicaid_ltss_reported_gross_earned_income",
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
                            _abd_mn_month_balance_b9(tp, return_b11_details=True)[:6]
                        )
                        t_is_hosp = np.asarray(
                            person("medicaid_ltss_is_hospital_inpatient", tp),
                            dtype=bool,
                        )
                        t_coc = np.where(t_is_hosp, 0.0, t_coc_raw)
                    has_exp_u_tp, has_exp_e_tp, has_agg_tp = (
                        _nh_explicit_income_streams(tp)
                    )
                    # Batch 15 R12 P1 #3: Match pathway routing when an explicit
                    # aggregate countable total coexists with higher gross wages
                    # by bounding earned income at the countable total.
                    t_earned = np.where(
                        has_agg_tp, np.minimum(t_earned, t_gross_ci), t_earned
                    )
                    t_net_u = np.maximum(t_gross_ci - t_earned, 0.0)
                    t_excl_ni_raw = max_(
                        person("medicaid_ltss_excluded_non_income", tp), 0
                    )
                    t_excl_ni_res = person(
                        "medicaid_ltss_excluded_non_income_precision_residual", tp
                    )
                    t_excl_ni = np.where(
                        t_excl_ni_res != 0,
                        np.maximum(_with_residual64(t_excl_ni_raw, t_excl_ni_res), 0.0),
                        _recover_cents(t_excl_ni_raw),
                    )
                    t_excl_u_tp = t_excl_ni + _recover_cents(
                        max_(
                            person("medicaid_ltss_va_aid_and_attendance_income", tp), 0
                        )
                    )
                    # Batch 15 R11 P1 #1: Only reconstruct pre-exclusion gross when
                    # tp did NOT supply an aggregate countable-income override;
                    # aggregate countable totals must carry net without reapplying
                    # later-month exclusions.
                    t_gross_u = np.where(has_agg_tp, t_net_u, t_net_u + t_excl_u_tp)
                    t_nb_raw = _recover_cents(
                        max_(
                            person("medicaid_ltss_qit_adjusted_needs_based_income", tp),
                            0,
                        )
                    )
                    t_sl_nb = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_state_local_needs_based_assistance", tp
                            ),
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
                            np.maximum(
                                c_u - np.where(c_u_is_agg, 0.0, t_excl_u_tp), 0.0
                            ),
                            t_net_u,
                        )
                        t_nb_cnt = np.where(
                            carry_u_m & (~_nb_exp_tp) & (t_nb_raw == 0.0),
                            c_nb,
                            t_nb_cnt,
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
                                receives_ssi_for_period(
                                    person, prev_p, branch_name=_nh_bn
                                )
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
                                        "medicaid_ltss_impairment_related_work_expenses",
                                        tp,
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
                                        "medicaid_ltss_incurred_facility_care_expenses",
                                        tp,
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
                            person(
                                "nh_medicaid_ltss_prior_unused_medical_expenses", tp
                            ),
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
                    t_has_inc_fac = np.asarray(t_inc_fac_in, dtype=bool) & (
                        t_inc_fac > 0.0
                    )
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
                nh_stage2_1m = np.round(
                    np.maximum(nh_net64 - nh_pil, 0.0), 6
                ) <= np.round(nh_eff_fac64 + nh_exp64 + nh_prior64, 6)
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
                                "nh_medicaid_ltss_in_and_out_budget_start_offset",
                                period,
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
                            carried_earned_by_ym[(kp.start.year, kp.start.month)] = (
                                k_earned
                            )
                            k_has_u, k_has_e, k_has_agg = _nh_explicit_income_streams(
                                kp
                            )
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
                        person.get_holder(
                            "medicaid_ltss_incurred_facility_care_expenses"
                        )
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
                                    "medicaid_ltss_incurred_facility_care_expenses",
                                    period,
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
                    (state == states.HI)
                    & (setting == settings.INSTITUTIONAL)
                    & hi_mn_ok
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
                ca_inc_fac_f32 = np.asarray(
                    max_(
                        person("medicaid_ltss_incurred_facility_care_expenses", period),
                        0,
                    ),
                    dtype=np.float32,
                )
                ca_inc_fac_res = np.asarray(
                    person(
                        "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                        period,
                    ),
                    dtype=np.float32,
                )
                ca_inc_fac64 = np.where(
                    ca_inc_fac_res != 0.0,
                    ca_inc_fac_f32.astype(np.float64)
                    + ca_inc_fac_res.astype(np.float64),
                    _recover_cents(ca_inc_fac_f32),
                )
                ca_fac64 = np.where(ca_inc_fac64 > 0.0, ca_inc_fac64, ca_coc64)
                ca_base_pna64 = float(p.ca.medically_needy.personal_needs_allowance)
                ca_ther_wages64 = _recover_cents(
                    max_(person("ca_medicaid_ltss_therapeutic_wages", period), 0)
                )
                ca_ther_rate = float(p.ca.medically_needy.therapeutic_wages_rate)
                ca_mnl_1p = float(
                    p.ca.medically_needy.maintenance_need_level_one_person
                )
                ca_ther_add64 = np.minimum(
                    ca_ther_rate * ca_ther_wages64, ca_ther_rate * ca_mnl_1p
                )
                ca_mn_ov64 = _recover_cents(
                    person("ca_medicaid_ltss_maintenance_need_allowance", period)
                )
                # 22 CCR § 50605(a)(3) & DHCS ACWDL 26-23 p. 7: partial-month
                # institutional stays without a full calendar month receive the
                # $600 single-person maintenance need level automatically unless an
                # explicit ca_medicaid_ltss_maintenance_need_allowance override is set.
                ca_is_part_mo = np.asarray(
                    person(
                        "ca_medicaid_ltss_is_temporary_stay_without_full_calendar_month",
                        period,
                    ),
                    dtype=bool,
                )
                ca_pna64 = np.where(
                    ca_mn_ov64 >= 0.0,
                    ca_mn_ov64,
                    np.where(
                        ca_is_part_mo,
                        ca_mnl_1p,
                        ca_base_pna64 + ca_ther_add64,
                    ),
                )
                ca_fam64 = _recover_cents(
                    max_(person("ca_medicaid_ltss_family_allowance", period), 0)
                )
                ca_prem64 = _recover_cents(
                    max_(
                        person("ca_medicaid_ltss_health_insurance_premiums", period), 0
                    )
                )
                ca_ssi_excl64 = np.where(
                    ~cur_b11_ov_active,
                    np.minimum(
                        _recover_cents(
                            max_(person("medicaid_ltss_ssi_income", period), 0)
                        ),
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
                    & (np.round(ca_soc64, 6) <= np.round(ca_fac64 + cur_mn_exp64, 6))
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

                def _ny_inc_fac_at(tp):
                    _f32 = np.asarray(
                        max_(
                            person("medicaid_ltss_incurred_facility_care_expenses", tp),
                            0,
                        ),
                        dtype=np.float32,
                    )
                    _res = np.asarray(
                        person(
                            "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                            tp,
                        ),
                        dtype=np.float32,
                    )
                    return np.where(
                        _res != 0.0,
                        _f32.astype(np.float64) + _res.astype(np.float64),
                        _recover_cents(_f32),
                    )

                ny_coc64 = np.where(nc_is_hosp_cur, 0.0, cur_coc64)
                ny_inc_fac64 = _ny_inc_fac_at(period)
                ny_fac64 = np.where(ny_inc_fac64 > 0.0, ny_inc_fac64, ny_coc64)
                ny_is_art31 = np.asarray(
                    person("ny_medicaid_ltss_is_article_31_facility", period),
                    dtype=bool,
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
                    max_(
                        person("ny_medicaid_ltss_reduced_va_pension_income", period), 0
                    )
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
                    person(
                        "medicaid_ltss_countable_resources_precision_residual", period
                    ),
                    dtype=np.float32,
                )
                ny_ind_cr_f32 = np.asarray(
                    max_(
                        person("medicaid_ltss_individual_countable_resources", period),
                        0,
                    ),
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
                    if (
                        ny_cr_mk_h is not None
                        and period
                        in ny_cr_mk_h.get_input_periods(branch_name=branch_name)
                    ):
                        ny_cr_row_dir = np.asarray(
                            person(
                                "medicaid_ltss_countable_resources_explicit_marker",
                                period,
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
                    person(
                        "medicaid_ltss_is_initial_eligibility_determination", period
                    ),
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
                    np.full(person.count, bool(ny_csra_dir), dtype=bool)
                    | ny_csra_ov_exp
                )
                if ny_csra_dir and ny_cr_sim is not None:
                    ny_csra_mk_h = person.get_holder(
                        "medicaid_ltss_csra_explicit_marker"
                    )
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
                        person(
                            "medicaid_ltss_csra_resources_awaiting_transfer", period
                        ),
                        0,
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
                        ny_await_f32.astype(np.float64)
                        + ny_await_res.astype(np.float64),
                        _recover_cents(ny_await_f32),
                    ),
                )
                ny_xfer_dis64 = np.minimum(
                    np.maximum(ny_await_xfer64, 0.0), ny_csra_val64
                )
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
                        np.asarray(
                            person.marital_unit.sum(ny_ind_res64), dtype=np.float64
                        ),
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
                ny_tot_bills_row64 = ny_fac64 + cur_mn_exp64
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
                            "ny_medicaid_ltss_community_spouse_actual_contribution",
                            period,
                        ),
                        0,
                    )
                )
                ny_entry_ci64 = cur_abd_mn_ci + ny_cs_contrib64
                if np.any(ny_is_temp_couple & ny_mu_is_2):
                    _, _, _, _, ny_ssi_comps = _abd_mn_month_balance_b9(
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
                ny_entry_ok = np.round(ny_entry_excess64, 6) <= np.round(
                    ny_rem_bills64, 6
                )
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
                        _, pm_abd_ny, _, pm_exp_ny, pm_ssi_comps_ny = (
                            _abd_mn_month_balance_b9(pm_ny, return_components=True)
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
                        pm_inc_fac_ny = _ny_inc_fac_at(pm_ny)
                        pm_bills_ny = (
                            pm_exp_ny
                            if pm_ny in ny_exp_in_ps
                            else np.zeros(person.count, dtype=np.float64)
                        ) + pm_inc_fac_ny
                        pm_bills_ny = np.where(
                            ny_is_temp_couple & ny_mu_is_2,
                            np.asarray(
                                person.marital_unit.sum(pm_bills_ny), dtype=np.float64
                            ),
                            pm_bills_ny,
                        )
                        # Batch 16 R6 P1 #3 & R9 P1 #3: Under 18 NYCRR § 360-4.8 /
                        # N.Y. SSL § 366-c, prior-month medical bills already
                        # consumed to offset excess resources in pm_ny cannot be
                        # reused for income spenddown — INCLUDING community-spouse
                        # CSRA, spousal refusal, pre-1989, and continuing transfer
                        # protections evaluated at pm_ny.
                        pm_p_fin_ny = parameters(
                            pm_ny
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial
                        pm_has_cs_ny = np.asarray(
                            person("medicaid_ltss_has_community_spouse", pm_ny),
                            dtype=bool,
                        )
                        pm_au_ny = person(
                            "medicaid_ltss_non_delaware_assistance_unit_size", pm_ny
                        )
                        pm_is_entry_ny = np.asarray(
                            person(
                                "ny_medicaid_ltss_is_entry_or_temporary_stay", pm_ny
                            ),
                            dtype=bool,
                        )
                        pm_is_temp_cpl_ny = (
                            pm_is_entry_ny & (pm_au_ny == 2) & (~pm_has_cs_ny)
                        )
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
                                    "medicaid_ltss_individual_countable_resources",
                                    pm_ny,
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
                            pm_is_temp_cpl_ny & ny_mu_is_2,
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
                            pm_is_temp_cpl_ny,
                            float(pm_p_ny.resources.couple),
                            float(pm_p_ny.resources.individual),
                        )
                        if np.any(pm_has_cs_ny):
                            pm_sp_cents = person(
                                "medicaid_ltss_community_spouse_countable_resources_cents",
                                pm_ny,
                            )
                            pm_sp_f32_raw = np.asarray(
                                max_(
                                    person(
                                        "medicaid_ltss_community_spouse_countable_resources",
                                        pm_ny,
                                    ),
                                    0,
                                ),
                                dtype=np.float32,
                            )
                            pm_sp_dir_row = _row_explicit_input_in_sim(
                                person,
                                pm_ny,
                                "medicaid_ltss_community_spouse_countable_resources",
                                branch_name=branch_name,
                            )
                            pm_sp_ext_f32 = np.asarray(
                                max_(
                                    person(
                                        "medicaid_ltss_non_delaware_community_spouse_countable_resources",
                                        pm_ny,
                                    ),
                                    0,
                                ),
                                dtype=np.float32,
                            )
                            pm_sp_mu_f32 = np.asarray(
                                person.marital_unit.sum(pm_ind_f32_ny) - pm_ind_f32_ny,
                                dtype=np.float32,
                            )
                            pm_sp_f32 = np.where(
                                pm_sp_dir_row,
                                pm_sp_f32_raw,
                                np.where(ny_mu_is_2, pm_sp_mu_f32, pm_sp_ext_f32),
                            )
                            pm_sp_res_dir = np.asarray(
                                person(
                                    "medicaid_ltss_community_spouse_countable_resources_precision_residual",
                                    pm_ny,
                                ),
                                dtype=np.float32,
                            )
                            pm_sp_res_ext = np.asarray(
                                person(
                                    "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
                                    pm_ny,
                                ),
                                dtype=np.float32,
                            )
                            pm_sp_mu_res = np.asarray(
                                person.marital_unit.sum(pm_ind_res_ny) - pm_ind_res_ny,
                                dtype=np.float32,
                            )
                            pm_sp_res_v = np.where(
                                pm_sp_dir_row,
                                pm_sp_res_dir,
                                np.where(ny_mu_is_2, pm_sp_mu_res, pm_sp_res_ext),
                            )
                            pm_sp_res64 = np.where(
                                pm_sp_cents >= 0,
                                pm_sp_cents.astype(np.float64) / 100.0,
                                np.where(
                                    pm_sp_res_v != 0.0,
                                    pm_sp_f32.astype(np.float64)
                                    + pm_sp_res_v.astype(np.float64),
                                    _recover_cents(pm_sp_f32),
                                ),
                            )
                            pm_is_init_ny = np.asarray(
                                person(
                                    "medicaid_ltss_is_initial_eligibility_determination",
                                    pm_ny,
                                ),
                                dtype=bool,
                            )
                            pm_pre_1989_ny = np.asarray(
                                person(
                                    "ny_medicaid_ltss_first_institutionalized_before_sept_30_1989",
                                    pm_ny,
                                ),
                                dtype=bool,
                            )
                            pm_refusal_ny = np.asarray(
                                person(
                                    "medicaid_ltss_community_spouse_refusal_exception",
                                    pm_ny,
                                ),
                                dtype=bool,
                            )
                            pm_csra_f32 = np.asarray(
                                max_(person("medicaid_ltss_csra", pm_ny), 0),
                                dtype=np.float32,
                            )
                            pm_csra_res = np.asarray(
                                person("medicaid_ltss_csra_precision_residual", pm_ny),
                                dtype=np.float32,
                            )
                            pm_csra_val64 = np.where(
                                pm_csra_res != 0.0,
                                pm_csra_f32.astype(np.float64)
                                + pm_csra_res.astype(np.float64),
                                _recover_cents(pm_csra_f32),
                            )
                            pm_await_cents = person(
                                "medicaid_ltss_csra_resources_awaiting_transfer_cents",
                                pm_ny,
                            )
                            pm_await_f32 = np.asarray(
                                max_(
                                    person(
                                        "medicaid_ltss_csra_resources_awaiting_transfer",
                                        pm_ny,
                                    ),
                                    0,
                                ),
                                dtype=np.float32,
                            )
                            pm_await_res = np.asarray(
                                person(
                                    "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual",
                                    pm_ny,
                                ),
                                dtype=np.float32,
                            )
                            pm_await_xfer64 = np.where(
                                pm_await_cents >= 0,
                                pm_await_cents.astype(np.float64) / 100.0,
                                np.where(
                                    pm_await_res != 0.0,
                                    pm_await_f32.astype(np.float64)
                                    + pm_await_res.astype(np.float64),
                                    _recover_cents(pm_await_f32),
                                ),
                            )
                            pm_xfer_dis64 = np.minimum(
                                np.maximum(pm_await_xfer64, 0.0), pm_csra_val64
                            )
                            pm_ord_init_ex = np.maximum(
                                pm_own_r64_ny
                                + pm_sp_res64
                                - pm_csra_val64
                                - pm_res_lim_ny,
                                0.0,
                            )
                            pm_ref_init_ex = np.maximum(
                                pm_own_r64_ny - pm_res_lim_ny, 0.0
                            )
                            pm_init_cs_ex = np.where(
                                pm_refusal_ny,
                                np.minimum(pm_ord_init_ex, pm_ref_init_ex),
                                pm_ord_init_ex,
                            )
                            pm_res_ex_ny = np.where(
                                pm_has_cs_ny & (~pm_pre_1989_ny) & pm_is_init_ny,
                                pm_init_cs_ex,
                                np.where(
                                    pm_has_cs_ny & (~pm_pre_1989_ny) & (~pm_is_init_ny),
                                    np.maximum(
                                        pm_own_r64_ny - pm_xfer_dis64 - pm_res_lim_ny,
                                        0.0,
                                    ),
                                    np.maximum(pm_res_ny - pm_res_lim_ny, 0.0),
                                ),
                            )
                        else:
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
                        (period in ny_exp_in_ps) | (ny_inc_fac64 > 0.0),
                        ny_rem_bills64,
                        0.0,
                    )
                    ny_acute_ok = np.round(ny_6m_liab64, 6) <= np.round(
                        ny_6m_bills64, 6
                    )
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

                def _dc_inc_fac_at(tp):
                    _f32 = np.asarray(
                        max_(
                            person("medicaid_ltss_incurred_facility_care_expenses", tp),
                            0,
                        ),
                        dtype=np.float32,
                    )
                    _res = np.asarray(
                        person(
                            "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                            tp,
                        ),
                        dtype=np.float32,
                    )
                    return np.where(
                        _res != 0.0,
                        _f32.astype(np.float64) + _res.astype(np.float64),
                        _recover_cents(_f32),
                    )

                dc_coc64 = np.where(nc_is_hosp_cur, 0.0, cur_coc64)
                dc_cur_inc_fac64 = _dc_inc_fac_at(period)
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

                _, _, _, _, dc_cur_comps = _abd_mn_month_balance_b9(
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
                dc_cur_mo_fac_ind64 = np.where(
                    dc_cur_inc_fac64 > 0.0, dc_cur_inc_fac64, dc_coc64
                )
                dc_cur_mo_fac64 = np.where(
                    dc_is_couple & (person.marital_unit.nb_persons() == 2),
                    np.asarray(
                        person.marital_unit.sum(dc_cur_mo_fac_ind64), dtype=np.float64
                    ),
                    dc_cur_mo_fac_ind64,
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
                    _, pm_abd_ci, pm_coc, pm_exp, pm_comps = _abd_mn_month_balance_b9(
                        pm, return_components=True
                    )
                    pm_hosp = np.asarray(
                        person("medicaid_ltss_is_hospital_inpatient", pm), dtype=bool
                    )
                    pm_inc_fac = _dc_inc_fac_at(pm)
                    pm_coc_eff = np.where(
                        pm_inc_fac > 0.0, pm_inc_fac, np.where(pm_hosp, 0.0, pm_coc)
                    )
                    pm_exp_eff = (
                        pm_exp
                        if pm in dc_exp_in_ps
                        else np.zeros(person.count, dtype=np.float64)
                    )
                    pm_ci_eff = _dc_couple_or_ind_ci(pm, pm_abd_ci, pm_comps)
                    pm_coc_grp = np.where(
                        dc_is_couple & (person.marital_unit.nb_persons() == 2),
                        np.asarray(
                            person.marital_unit.sum(pm_coc_eff), dtype=np.float64
                        ),
                        pm_coc_eff,
                    )
                    pm_exp_grp = np.where(
                        dc_is_couple & (person.marital_unit.nb_persons() == 2),
                        np.asarray(
                            person.marital_unit.sum(pm_exp_eff), dtype=np.float64
                        ),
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
                        dc_prior_ind_excess64
                        + np.maximum(pm_abd_ci - pm_mnil_ind, 0.0),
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
                        dc_rem_ind_excess64
                        + np.maximum(cur_abd_mn_ci - pf_mnil_ind, 0.0),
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
                dc_fut_mos = np.maximum(dc_rem_mos - 1.0, 0.0)
                dc_6mo_offset64 = (
                    dc_prior_coc64
                    + dc_cur_mo_fac64
                    + dc_fut_mos * dc_cur_coc64
                    + dc_prior_bills64
                    + dc_cur_exp_once64
                )
                dc_combined_ok = np.round(dc_6mo_excess64, 6) <= np.round(
                    dc_6mo_offset64, 6
                )
                dc_ind_6mo_excess64 = dc_prior_ind_excess64 + dc_rem_ind_excess64
                dc_ind_6mo_offset64 = (
                    dc_prior_ind_coc64
                    + dc_cur_mo_fac_ind64
                    + dc_fut_mos * dc_coc64
                    + dc_prior_ind_bills64
                    + dc_cur_ind_exp_once64
                )
                dc_separate_ok = np.round(dc_ind_6mo_excess64, 6) <= np.round(
                    dc_ind_6mo_offset64, 6
                )
                # CMS-approved SPA DC-22-0014 p. 10: same-room couples make ONE
                # coherent election for counting income AND resources together
                # (combined OR separate, whichever is more advantageous to the
                # couple) — computed by a single unified helper shared across
                # pathway, income, and resource gates (Batch 16 R9 P1 #1).
                dc_final_couple_ok = dc_combined_ok | dc_separate_ok
                (
                    dc_mu_couple,
                    dc_elect_comb,
                    _dc_comb_si_unused,
                    dc_eff_comb_inc_ok,
                    dc_eff_sep_inc_ok,
                ) = compute_dc_same_room_couple_election(
                    person, period, parameters, return_income_flags=True
                )
                if np.any(dc_mu_couple):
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
                    person.get_holder("medicaid_ltss_mmmna")
                    if md_sim is not None
                    else None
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
                                "medicaid_ltss_community_spouse_shelter_expenses",
                                target_p,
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
                    t_dir_res = person(
                        "medicaid_ltss_mmmna_precision_residual", target_p
                    )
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
                                "medicaid_ltss_countable_income_explicit_marker",
                                target_p,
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
                    # When aggregate countable_income is reformed, a shadowed
                    # individual override does NOT govern unless the aggregate
                    # reform passes through medicaid_ltss_individual_countable_income
                    # on that row (e.g. pure aggregate identity reform).
                    t_ind_ref = (
                        _is_reformed_in_tbs(
                            md_tbs,
                            "medicaid_ltss_individual_countable_income",
                            target_p,
                        )
                        if md_tbs is not None
                        else False
                    )
                    t_ci_ov = (
                        person("medicaid_ltss_countable_income_override", target_p) >= 0
                    ) & (not t_ci_abol)
                    t_ind_ov = (
                        person(
                            "medicaid_ltss_individual_countable_income_override",
                            target_p,
                        )
                        >= 0
                    ) & (not t_ind_abol)
                    t_ci_pt_row = np.zeros(person.count, dtype=bool)
                    if t_ci_ref and (not t_ind_ref):
                        _t_ci_called = set()
                        _t_ref_ci = eval_reformed_sparse_var_core(
                            person,
                            target_p,
                            parameters,
                            "medicaid_ltss_countable_income",
                            branch_name=branch_name,
                            called_vars=_t_ci_called,
                        )
                        if (
                            _t_ref_ci is not None
                            and "medicaid_ltss_individual_countable_income"
                            in _t_ci_called
                        ):
                            _t_ind_val = _recover_cents(
                                person(
                                    "medicaid_ltss_individual_countable_income",
                                    target_p,
                                )
                            )
                            t_ci_pt_row = np.isclose(
                                _recover_cents(_t_ref_ci),
                                _t_ind_val,
                                rtol=0.0,
                                atol=1e-4,
                            )
                    return (
                        t_ci_ov
                        | (t_ci_row & (not t_ci_abol))
                        | (
                            ((not t_ci_ref) | t_ci_pt_row)
                            & (t_ind_ov | (t_ind_row & (not t_ind_abol)))
                        )
                    )

                md_bn_w = (
                    getattr(md_sim, "branch_name", "default")
                    if md_sim is not None
                    else "default"
                )
                init_h_w = (
                    person.get_holder(
                        "medicaid_ltss_is_initial_eligibility_determination"
                    )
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
                            "medicaid_ltss_is_initial_eligibility_determination",
                            p_check,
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

                def _md_excl_int_div_at(mp):
                    # 42 U.S.C. § 1382a(b)(23) & 42 U.S.C. § 1396a(a)(10)(C)(i)(III):
                    # exclude interest and ordinary dividends from countable resources
                    # alongside COMAR 10.09.24.07J(26) / MD-09-03 item 5 bank interest
                    # (which applies independently even when interest is federally
                    # countable, such as retained retroactive SSI/RSDI funds). When
                    # gross unearned income is reformed, probe the reformed formula on
                    # a lightweight clone with interest/dividends zeroed per row so
                    # the federal exclusion applies per applicant regardless of
                    # formula spelling or vectorized conditionals.
                    gu_ref_mp = (
                        any(
                            _is_reformed_in_tbs(md_tbs, _un_vn, mp)
                            or _is_reformed_in_tbs(md_tbs, _un_vn, mp.this_year)
                            for _un_vn in (
                                "medicaid_ltss_gross_unearned_income",
                                "ssi_unearned_income",
                                "medicaid_ltss_interest_income",
                                "medicaid_ltss_dividend_income",
                                "taxable_interest_income",
                                "tax_exempt_interest_income",
                                "interest_income",
                                "ordinary_dividend_income",
                                "qualified_dividend_income",
                                "non_qualified_dividend_income",
                                "dividend_income",
                            )
                        )
                        if md_tbs is not None
                        else False
                    )
                    if not gu_ref_mp and md_tbs is not None:
                        try:
                            from policyengine_us.system import (
                                system as _md_ssi_base_sys,
                            )

                            # Check BOTH `mp` and `mp.this_year` (Jan 1) because
                            # gross unearned income reads annual SSI sources at
                            # `this_year` (Batch 10 R38 P1 #2).
                            for _chk_ssi_p in (mp, mp.this_year):
                                _cur_ssi_u = tuple(
                                    parameters(
                                        _chk_ssi_p
                                    ).gov.ssa.ssi.income.sources.unearned
                                )
                                _base_ssi_u = tuple(
                                    _md_ssi_base_sys.parameters(
                                        _chk_ssi_p
                                    ).gov.ssa.ssi.income.sources.unearned
                                )
                                if _cur_ssi_u != _base_ssi_u:
                                    gu_ref_mp = True
                                    break
                        except Exception:
                            pass
                    if (
                        gu_ref_mp
                        and md_sim is not None
                        and not getattr(md_sim, "_in_md_ref_int_probe", False)
                    ):
                        raw_i_full = _recover_cents(
                            max_(person("medicaid_ltss_interest_income", mp), 0)
                        )
                        raw_i_rep = _recover_cents(
                            max_(
                                person("medicaid_ltss_reported_interest_income", mp), 0
                            )
                        )
                        raw_d_full = _recover_cents(
                            max_(person("medicaid_ltss_dividend_income", mp), 0)
                        )
                        raw_d_rep = _recover_cents(
                            max_(
                                person("medicaid_ltss_reported_dividend_income", mp), 0
                            )
                        )
                        gu_base_mp = _recover_cents(
                            person("medicaid_ltss_gross_unearned_income", mp)
                        )
                        raw_i = raw_i_rep
                        raw_d = raw_d_rep

                        def _probe_zero_vars(var_names, full_arr, rep_arr):
                            if not np.any(full_arr > 0.0):
                                return rep_arr
                            try:
                                cl_p = md_sim.clone(clone_tax_benefit_system=False)
                            except TypeError:
                                cl_p = md_sim.clone()
                            cl_p._in_md_ref_int_probe = True
                            z_arr = np.zeros(person.count, dtype=np.float32)
                            cl_vars = cl_p.tax_benefit_system.variables
                            for vn in var_names:
                                vo = cl_vars.get(vn)
                                if vo is None or getattr(vo, "is_neutralized", False):
                                    continue
                                vp = (
                                    mp
                                    if getattr(vo, "definition_period", None) == MONTH
                                    else mp.this_year
                                )
                                try:
                                    # Batch 10 R36 P1 #6: Preserve missing (-1)
                                    # sentinel on reported_* inputs so zeroing
                                    # never flips a formula's `reported >= 0`
                                    # branch from missing to explicit $0.
                                    if vn in (
                                        "medicaid_ltss_reported_interest_income",
                                        "medicaid_ltss_reported_dividend_income",
                                    ):
                                        cur_r_v = np.asarray(
                                            person(vn, vp), dtype=np.float32
                                        )
                                        if not np.any(cur_r_v > 0.0):
                                            continue
                                        set_v = np.where(
                                            cur_r_v >= 0.0, 0.0, cur_r_v
                                        ).astype(np.float32)
                                        cl_p.set_input(vn, vp, set_v)
                                    else:
                                        cl_p.set_input(vn, vp, z_arr)
                                except Exception:
                                    pass
                            if hasattr(cl_p, "drop_computed_arrays"):
                                try:
                                    cl_p.drop_computed_arrays()
                                except Exception:
                                    pass
                            gu_zero = _recover_cents(
                                cl_p.calculate(
                                    "medicaid_ltss_gross_unearned_income", mp
                                )
                            )
                            return np.maximum(
                                np.clip(
                                    np.round(gu_base_mp - gu_zero, 6), 0.0, full_arr
                                ),
                                rep_arr,
                            )

                        _int_probe_vars = (
                            "medicaid_ltss_reported_interest_income",
                            "medicaid_ltss_interest_income",
                            "taxable_interest_income",
                            "tax_exempt_interest_income",
                            "interest_income",
                        )
                        _div_probe_vars = (
                            "medicaid_ltss_reported_dividend_income",
                            "medicaid_ltss_dividend_income",
                            "ordinary_dividend_income",
                            "qualified_dividend_income",
                            "non_qualified_dividend_income",
                            "dividend_income",
                        )
                        raw_i = _probe_zero_vars(
                            _int_probe_vars,
                            raw_i_full,
                            raw_i_rep,
                        )
                        raw_d = _probe_zero_vars(
                            _div_probe_vars,
                            raw_d_full,
                            raw_d_rep,
                        )
                        # Batch 10 R38 P1 #3: When a reform caps interest and
                        # dividends jointly (e.g. min(interest + dividends, $100)),
                        # zeroing either alone can leave gross unchanged; probe
                        # zeroing BOTH together so the full jointly included
                        # amount receives the 42 U.S.C. § 1382a(b)(23) exclusion.
                        if np.any((raw_i_full > 0.0) & (raw_d_full > 0.0)):
                            raw_id_joint = _probe_zero_vars(
                                _int_probe_vars + _div_probe_vars,
                                raw_i_full + raw_d_full,
                                raw_i_rep + raw_d_rep,
                            )
                            raw_id_rem = np.maximum(
                                np.round(raw_id_joint - (raw_i + raw_d), 6), 0.0
                            )
                            raw_i = raw_i + raw_id_rem
                    elif gu_ref_mp:
                        raw_i = _recover_cents(
                            max_(
                                person("medicaid_ltss_reported_interest_income", mp), 0
                            )
                        )
                        raw_d = _recover_cents(
                            max_(
                                person("medicaid_ltss_reported_dividend_income", mp), 0
                            )
                        )
                    else:
                        raw_i = _recover_cents(
                            max_(person("medicaid_ltss_interest_income", mp), 0)
                        )
                        raw_d = _recover_cents(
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
                    bank_i = _recover_cents(
                        max_(
                            person("md_medicaid_ltss_excluded_bank_interest", mp),
                            0,
                        )
                    )
                    fed_id_excl = np.maximum(raw_i + raw_d - countable_id, 0.0)
                    raw_bank_ovl = _recover_cents(
                        person(
                            "md_medicaid_ltss_excluded_bank_interest_overlapping_federal_exclusion",
                            mp,
                        )
                    )
                    non_bank_id = np.maximum(raw_i - bank_i, 0.0) + raw_d
                    min_bank_ovl = np.minimum(
                        bank_i, np.maximum(fed_id_excl - non_bank_id, 0.0)
                    )
                    max_bank_ovl = np.minimum(bank_i, np.minimum(raw_i, fed_id_excl))
                    bank_ovl_eff = np.where(
                        raw_bank_ovl >= 0.0,
                        np.clip(raw_bank_ovl, min_bank_ovl, max_bank_ovl),
                        max_bank_ovl,
                    )
                    extra_bank_i = np.maximum(bank_i - bank_ovl_eff, 0.0)
                    return fed_id_excl + extra_bank_i

                def _md_month_avail_and_proj(target_p, use_cur_vals=False):
                    if use_cur_vals:
                        t_gross = cur_wi_gross_ci
                        t_coc = cur_coc64
                        t_exp = cur_mn_exp64
                        t_pw = pathway
                    else:
                        _, _, t_coc, t_exp, t_gross = _abd_mn_month_balance_b9(target_p)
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
                        max_(
                            person("md_medicaid_ltss_guardianship_pna_addon", target_p),
                            0,
                        )
                    )
                    t_g_2 = _recover_cents(
                        max_(
                            person(
                                "md_medicaid_ltss_second_guardian_pna_addon", target_p
                            ),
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
                        person(
                            "medicaid_ltss_community_spouse_countable_income", target_p
                        )
                    )
                    # Use exact float64 shelter-formula MMMNA for Maryland's monthly
                    # COMAR 10.09.24.10D(6) L98 available-income determination (not
                    # float32 public MMMNA).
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
                                "md_medicaid_ltss_income_made_available_to_spouse",
                                target_p,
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
                                person(
                                    "md_medicaid_ltss_d2f_medical_expenses", target_p
                                ),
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
                        np.minimum(_md_excl_int_div_at(target_p), t_gross),
                    )
                    t_is_hosp = np.asarray(
                        ltss_is_hospital_inpatient_at(person, target_p, parameters),
                        dtype=bool,
                    )
                    t_coc_explicit = person(
                        "medicaid_ltss_cost_of_care_explicit_marker", target_p
                    )
                    t_coc_has_calc = _has_active_calculation(
                        "medicaid_ltss_cost_of_care", target_p
                    ) or (
                        _is_reformed_in_tbs(
                            md_tbs, "medicaid_ltss_cost_of_care", target_p
                        )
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

                def _md_net_infreq_u_at(mp, int_val):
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
                    # COMAR 10.09.24.07J(15) & (26): never deduct overlapping
                    # excluded bank interest twice (neither in current receipts
                    # nor in prior 6-month cap usage). Default -1 fails closed
                    # by treating min(raw_iu, int_val) as overlapping; explicit
                    # >= 0 removes min(raw_ovl, int_val).
                    int_ovl = np.where(
                        raw_ovl >= 0.0,
                        np.minimum(raw_ovl, int_val),
                        int_val,
                    )
                    raw_other_ovl = _recover_cents(
                        person(
                            "medicaid_ltss_infrequent_unearned_overlapping_other_exclusions",
                            mp,
                        )
                    )
                    md_nb_aid_mp = np.where(
                        np.asarray(
                            person(
                                "medicaid_ltss_state_local_needs_based_assistance_explicit_marker",
                                mp,
                            ),
                            dtype=bool,
                        )
                        | _has_active_calculation(
                            "medicaid_ltss_state_local_needs_based_assistance", mp
                        ),
                        _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_state_local_needs_based_assistance",
                                    mp,
                                ),
                                0,
                            )
                        ),
                        0.0,
                    )
                    md_non_int_other = (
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
                        + md_nb_aid_mp
                    )
                    other_ovl = np.where(
                        raw_other_ovl >= 0.0,
                        np.minimum(raw_other_ovl, md_non_int_other),
                        md_non_int_other,
                    )
                    eff_ovl = np.minimum(raw_iu, int_ovl + other_ovl)
                    return np.maximum(raw_iu - eff_ovl, 0.0)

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
                    max_b = (
                        int(np.max(win_start_offset)) if win_start_offset.size else 0
                    )
                    for back in range(max_b, 0, -1):
                        in_win = win_start_offset >= back
                        if not np.any(in_win):
                            continue
                        pp = target_p.offset(-back, "month")
                        pp_ov = _md_has_ci_override_at(pp)
                        pp_pw = person("medicaid_ltss_financial_pathway", pp)
                        pp_mn = (pp_pw == pathways.INSTITUTIONAL_MEDICALLY_NEEDY) | (
                            pp_pw == pathways.SPECIAL_INCOME
                        )
                        pp_int_raw = _md_excl_int_div_at(pp)
                        if np.any(in_win & pp_mn & (~pp_ov) & (pp_int_raw > 0)):
                            pp_gross = _abd_mn_month_balance_b9(pp)[4]
                            pp_interest = np.where(
                                pp_ov, 0.0, np.minimum(pp_int_raw, pp_gross)
                            )
                        else:
                            pp_interest = np.zeros_like(t_gross, dtype=np.float64)
                        pp_u_raw = np.where(
                            pp_mn & (~pp_ov),
                            _md_net_infreq_u_at(pp, pp_interest),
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
                            + np.minimum(
                                pp_u_raw, np.maximum(pp_u_cap - t_u_used, 0.0)
                            ),
                            t_u_used,
                        )
                    t_q_start = ((target_p.start.month - 1) // 3) * 3 + 1
                    for pm in range(t_q_start, target_p.start.month):
                        pp = target_p.offset(pm - target_p.start.month, "month")
                        pp_ov = _md_has_ci_override_at(pp)
                        pp_pw = person("medicaid_ltss_financial_pathway", pp)
                        pp_mn = (pp_pw == pathways.INSTITUTIONAL_MEDICALLY_NEEDY) | (
                            pp_pw == pathways.SPECIAL_INCOME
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
                    t_u_raw = _md_net_infreq_u_at(target_p, t_interest)
                    t_e_raw = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_infrequent_or_irregular_earned_income",
                                target_p,
                            ),
                            0,
                        )
                    )
                    is_mn_no_ov = (
                        (t_pw == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
                        | (t_pw == pathways.SPECIAL_INCOME)
                    ) & ~t_has_ov
                    u_excl = np.where(
                        is_mn_no_ov,
                        np.minimum(
                            np.minimum(t_u_raw, np.maximum(t_u_cap - t_u_used, 0.0)),
                            np.maximum(t_gross - t_interest, 0.0),
                        ),
                        0.0,
                    )
                    e_excl = np.where(
                        is_mn_no_ov,
                        np.minimum(
                            np.minimum(t_e_raw, np.maximum(t_e_cap - t_e_used, 0.0)),
                            np.maximum(t_gross - t_interest - u_excl, 0.0),
                        ),
                        0.0,
                    )
                    return u_excl, e_excl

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
                md_infreq_u, md_infreq_e = _md_infreq_excl_at(
                    period,
                    md_win_back,
                    md_gross_cur,
                    md_interest,
                    pathway,
                    md_has_ci_ov,
                )
                # COMAR 10.09.24.07K, Maryland Medicaid Manual § 1000.1(h)-(i),
                # and 42 CFR § 435.831(b)(2): apply ABD income disregards ($20
                # general disregard on non-needs-based unearned income with
                # carryover to earned income, student earned-income exclusion,
                # $65 + IRWE + 1/2 earned-income disregard, and post-halving
                # blind work expenses) to medically needy countable income
                # after COMAR 10.09.24.07J exclusions and before COMAR
                # 10.09.24.10D(2) institutional deductions.
                (
                    _,
                    md_earned_cur,
                    md_unearned_cur,
                    md_nb_bar_cur,
                    md_irwe_cur,
                    md_bwe_cur,
                    md_stu_cur,
                    md_used_scalar_ov,
                ) = _abd_mn_month_balance_b9(period, return_md_components=True)
                md_ssi_ex = parameters(period).gov.ssa.ssi.income.exclusions
                # COMAR 10.09.24.07K(3) & Approved SPA MD-09-03 item 10:
                # 50% cost-to-produce deduction on gross passive rental income
                # and gross self-employment income when annual sources are used
                # (no itemized business expenses supplied).
                md_rep_u_k3 = person(
                    "medicaid_ltss_reported_gross_unearned_income", period
                )
                md_ov_u_k3 = person(
                    "medicaid_ltss_gross_unearned_income_override", period
                )
                md_rent_mo_full = np.maximum(
                    _recover_cents(person("rental_income", period.this_year))
                    / MONTHS_IN_YEAR,
                    0.0,
                )
                md_rent_included = md_rent_mo_full
                _md_sim_k3 = getattr(person, "simulation", None)
                _md_tbs_k3 = (
                    _md_sim_k3.tax_benefit_system if _md_sim_k3 is not None else None
                )
                if (
                    np.any(
                        (md_rep_u_k3 == -1) & (md_ov_u_k3 < 0) & (md_rent_mo_full > 0.0)
                    )
                    and _md_sim_k3 is not None
                    and not getattr(_md_sim_k3, "_in_md_ref_rent_probe", False)
                ):
                    from policyengine_us.tools.ltss_mn_inputs import (
                        _is_var_reformed as _is_var_reformed_k3,
                    )

                    _rent_gu_ref = any(
                        _is_var_reformed_k3(_md_tbs_k3, vn, period_obj=period)
                        for vn in (
                            "medicaid_ltss_gross_unearned_income",
                            "ssi_unearned_income",
                            "rental_income",
                        )
                    )
                    if not _rent_gu_ref:
                        try:
                            from policyengine_us.system import (
                                system as _md_r_base_sys,
                            )

                            for _rp_chk in (period, period.this_year):
                                if tuple(
                                    parameters(
                                        _rp_chk
                                    ).gov.ssa.ssi.income.sources.unearned
                                ) != tuple(
                                    _md_r_base_sys.parameters(
                                        _rp_chk
                                    ).gov.ssa.ssi.income.sources.unearned
                                ):
                                    _rent_gu_ref = True
                                    break
                        except Exception:
                            pass
                    if _rent_gu_ref:
                        try:
                            _cl_rent = _md_sim_k3.clone(clone_tax_benefit_system=False)
                        except TypeError:
                            _cl_rent = _md_sim_k3.clone()
                        _cl_rent._in_md_ref_rent_probe = True
                        try:
                            _cl_rent.set_input(
                                "rental_income",
                                period.this_year,
                                np.zeros(person.count, dtype=np.float32),
                            )
                        except Exception:
                            pass
                        if hasattr(_cl_rent, "drop_computed_arrays"):
                            try:
                                _cl_rent.drop_computed_arrays()
                            except Exception:
                                pass
                        _gu_with_r = _recover_cents(
                            person("medicaid_ltss_gross_unearned_income", period)
                        )
                        _gu_no_r = _recover_cents(
                            _cl_rent.calculate(
                                "medicaid_ltss_gross_unearned_income", period
                            )
                        )
                        md_rent_included = np.clip(
                            np.round(_gu_with_r - _gu_no_r, 6), 0.0, md_rent_mo_full
                        )
                md_rent_ded = np.where(
                    (md_rep_u_k3 == -1) & (md_ov_u_k3 < 0),
                    0.5 * md_rent_included,
                    0.0,
                )
                md_rep_e_k3 = person(
                    "medicaid_ltss_reported_gross_earned_income", period
                )
                md_ov_e_k3 = person(
                    "medicaid_ltss_gross_earned_income_override", period
                )
                md_seas_k3 = _recover_cents(
                    person(
                        "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income",
                        period.this_year,
                    )
                )
                md_se_mo_k3 = np.maximum(
                    _recover_cents(person("self_employment_income", period.this_year))
                    / MONTHS_IN_YEAR,
                    0.0,
                ) + np.maximum(
                    _recover_cents(
                        person("sstb_self_employment_income", period.this_year)
                    )
                    / MONTHS_IN_YEAR,
                    0.0,
                )
                md_se_ded = np.where(
                    (md_rep_e_k3 == -1) & (md_ov_e_k3 < 0),
                    0.5 * np.minimum(md_se_mo_k3, md_earned_cur),
                    0.0,
                )
                md_unearned_k3 = np.maximum(md_unearned_cur - md_rent_ded, 0.0)
                md_earned_k3 = np.maximum(md_earned_cur - md_se_ded, 0.0)
                md_int_u = np.minimum(md_interest, md_unearned_k3)
                md_int_rem = np.maximum(md_interest - md_int_u, 0.0)
                md_u_after_j = np.maximum(md_unearned_k3 - md_int_u - md_infreq_u, 0.0)
                md_e_after_j = np.maximum(md_earned_k3 - md_int_rem - md_infreq_e, 0.0)
                md_gen_u = np.minimum(
                    np.maximum(md_u_after_j - md_nb_bar_cur, 0.0),
                    float(md_ssi_ex.general),
                )
                md_unused_gen = np.maximum(float(md_ssi_ex.general) - md_gen_u, 0.0)
                md_e_after_stu = np.maximum(
                    md_e_after_j - np.minimum(md_stu_cur, md_e_after_j), 0.0
                )
                md_countable_earned_mn = np.maximum(
                    np.maximum(
                        md_e_after_stu
                        - md_irwe_cur
                        - md_unused_gen
                        - float(md_ssi_ex.earned),
                        0.0,
                    )
                    * (1.0 - float(md_ssi_ex.earned_share))
                    - md_bwe_cur,
                    0.0,
                )
                md_countable_net_mn = np.where(
                    md_used_scalar_ov,
                    np.maximum(md_gross_cur, 0.0),
                    (md_u_after_j - md_gen_u) + md_countable_earned_mn,
                )
                # COMAR 10.09.24.07, .10, and Maryland Medicaid Manual § 1000.1(h):
                # apply ABD disregards to the applicant's own income for BOTH
                # categorically needy (SPECIAL_INCOME) and medically needy
                # institutional care-cost determinations (unless direct/reformed
                # countable income already supplies post-disregard income).
                md_countable_for_d2 = md_countable_net_mn
                # COMAR 10.09.24.10D(2)(f) & D(6): deduct allowable D(2)(f) medical
                # expenses (Medicare/health insurance premiums, deductibles,
                # coinsurance; non-covered necessary services) BEFORE testing
                # available income against projected cost of care under D(6).
                md_avail_pre_spenddown = np.maximum(
                    md_countable_for_d2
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
                md_available_ok = np.zeros_like(
                    va_institutional_mn_eligible, dtype=bool
                )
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
                    state == states.KS,
                    special_income_eligible
                    & np.where(ks_is_general_hosp, ks_stage1_ok, ks_stage2_ok),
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
                                    np.where(
                                        state == states.NH,
                                        True,
                                        special_income_eligible,
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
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


def compute_dc_same_room_couple_election(
    person, period, parameters, return_income_flags=False
):
    """Compute the coherent DC same-room couple combined-vs-separate election
    (CMS-approved SPA DC-22-0014 p. 10) directly from `person`'s current branch
    state — without any shared simulation-level cache or public income-formula
    invocation — so nested same-named branches never leak elections, 2-arg
    income reforms never raise TypeError, and pathway/income/resource gates
    share ONE exact budget calculation including SSI quarterly irregular-income
    exclusions, explicit countable-income overrides, and incurred facility care."""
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
        if return_income_flags:
            return dc_mu_couple, z_b, z_f, z_b, z_b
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

    def _dc_inc_fac_helper(mp):
        _f32 = np.asarray(
            max_(person("medicaid_ltss_incurred_facility_care_expenses", mp), 0),
            dtype=np.float32,
        )
        _res = np.asarray(
            person(
                "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                mp,
            ),
            dtype=np.float32,
        )
        return np.where(
            _res != 0.0,
            _f32.astype(np.float64) + _res.astype(np.float64),
            _recover_cents(_f32),
        )

    def _dc_month_parts(mp):
        ssi_ex = parameters(mp).gov.ssa.ssi.income.exclusions
        ge_eff64, ge_is_ref = compute_medicaid_ltss_gross_earned_effective64(
            person, mp, parameters, branch_name=branch_name
        )
        qit_e = person("medicaid_ltss_qit_adjusted_earned_income", mp)
        qit_u = person("medicaid_ltss_qit_adjusted_unearned_income", mp)
        mn_e_raw = (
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
        # Quarterly SSI infrequent/irregular unearned ($60/qtr) and earned
        # ($30/qtr) exclusions (42 U.S.C. § 1382a(b)(3); 20 C.F.R.
        # §§ 416.1112(c)(2), 416.1124(c)(6)), computed separately for
        # individual budgets and with a single couple cap for combined budgets.
        infreq_u_cap = float(ssi_ex.infrequent_or_irregular.unearned_quarterly_cap)
        infreq_e_cap = float(ssi_ex.infrequent_or_irregular.earned_quarterly_cap)
        q_start_m = ((mp.start.month - 1) // 3) * 3 + 1
        q_u_used = np.zeros(person.count, dtype=np.float64)
        q_e_used = np.zeros(person.count, dtype=np.float64)
        cq_u_used = np.zeros(person.count, dtype=np.float64)
        cq_e_used = np.zeros(person.count, dtype=np.float64)
        for qm in range(q_start_m, mp.start.month):
            qp = mp.offset(qm - mp.start.month, "month")
            qp_ex = parameters(qp).gov.ssa.ssi.income.exclusions
            qp_u_cap = float(qp_ex.infrequent_or_irregular.unearned_quarterly_cap)
            qp_e_cap = float(qp_ex.infrequent_or_irregular.earned_quarterly_cap)
            qu_c = _recover_cents(
                max_(
                    person("medicaid_ltss_infrequent_or_irregular_unearned_income", qp),
                    0,
                )
            )
            qe_c = _recover_cents(
                max_(
                    person("medicaid_ltss_infrequent_or_irregular_earned_income", qp),
                    0,
                )
            )
            q_u_used = q_u_used + np.minimum(qu_c, np.maximum(qp_u_cap - q_u_used, 0.0))
            q_e_used = q_e_used + np.minimum(qe_c, np.maximum(qp_e_cap - q_e_used, 0.0))
            cqu_c = np.asarray(person.marital_unit.sum(qu_c), dtype=np.float64)
            cqe_c = np.asarray(person.marital_unit.sum(qe_c), dtype=np.float64)
            cq_u_used = cq_u_used + np.minimum(
                cqu_c, np.maximum(qp_u_cap - cq_u_used, 0.0)
            )
            cq_e_used = cq_e_used + np.minimum(
                cqe_c, np.maximum(qp_e_cap - cq_e_used, 0.0)
            )
        cur_iu = _recover_cents(
            max_(person("medicaid_ltss_infrequent_or_irregular_unearned_income", mp), 0)
        )
        cur_ie = _recover_cents(
            max_(person("medicaid_ltss_infrequent_or_irregular_earned_income", mp), 0)
        )
        ind_iu_ex = np.minimum(cur_iu, np.maximum(infreq_u_cap - q_u_used, 0.0))
        ind_ie_ex = np.minimum(cur_ie, np.maximum(infreq_e_cap - q_e_used, 0.0))
        cpl_iu_ex = np.minimum(
            np.asarray(person.marital_unit.sum(cur_iu), dtype=np.float64),
            np.maximum(infreq_u_cap - cq_u_used, 0.0),
        )
        cpl_ie_ex = np.minimum(
            np.asarray(person.marital_unit.sum(cur_ie), dtype=np.float64),
            np.maximum(infreq_e_cap - cq_e_used, 0.0),
        )

        mn_u_base = np.maximum(
            mn_u_gross - mn_va_aa - mn_non_inc - int_div_ex - mn_ssi, 0.0
        )
        mn_u_net = np.maximum(mn_u_base - ind_iu_ex, 0.0)
        mn_e = np.maximum(mn_e_raw - ind_ie_ex, 0.0)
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
        ind_ov_v = _recover_cents(
            person("medicaid_ltss_individual_countable_income_override", mp)
        )
        ci_mk = np.asarray(
            person("medicaid_ltss_countable_income_explicit_marker", mp), dtype=bool
        )
        ind_ci_mk = np.asarray(
            person("medicaid_ltss_individual_countable_income_explicit_marker", mp),
            dtype=bool,
        )
        has_ov = (ov_v >= 0.0) | ci_mk | (ind_ov_v >= 0.0) | ind_ci_mk
        ci_direct = _recover_cents(
            max_(person("medicaid_ltss_countable_income", mp), 0)
        )
        ind_ci_direct = _recover_cents(
            max_(person("medicaid_ltss_individual_countable_income", mp), 0)
        )
        ind_ci = np.where(
            ov_v >= 0.0,
            ov_v,
            np.where(
                ci_mk,
                ci_direct,
                np.where(
                    ind_ov_v >= 0.0,
                    ind_ov_v,
                    np.where(ind_ci_mk, ind_ci_direct, ind_abd_ci),
                ),
            ),
        )
        comb_un = np.maximum(
            np.asarray(person.marital_unit.sum(mn_u_base), dtype=np.float64)
            - cpl_iu_ex,
            0.0,
        )
        comb_nb = np.asarray(person.marital_unit.sum(mn_nb_bar), dtype=np.float64)
        comb_ea = np.maximum(
            np.asarray(person.marital_unit.sum(mn_e_raw), dtype=np.float64) - cpl_ie_ex,
            0.0,
        )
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
        inc_fac_eff = _dc_inc_fac_helper(mp)
        exp_eff = _recover_cents(
            max_(person("medicaid_ltss_medically_needy_expenses", mp), 0)
        )
        return ind_ci, comb_ci, coc_eff, inc_fac_eff, exp_eff

    cur_ind_ci, cur_comb_ci, cur_coc, cur_inc_fac, cur_exp = _dc_month_parts(period)
    cur_mo_fac_ind = np.where(cur_inc_fac > 0.0, cur_inc_fac, cur_coc)
    cur_comb_coc = np.asarray(person.marital_unit.sum(cur_coc), dtype=np.float64)
    cur_comb_mo_fac = np.asarray(
        person.marital_unit.sum(cur_mo_fac_ind), dtype=np.float64
    )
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
        pm_ind_ci, pm_comb_ci, pm_coc, pm_inc_fac, pm_exp = _dc_month_parts(pm)
        pm_fac = np.where(pm_inc_fac > 0.0, pm_inc_fac, pm_coc)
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
            prior_coc + np.asarray(person.marital_unit.sum(pm_fac), dtype=np.float64),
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
        prior_ind_coc = np.where(in_win, prior_ind_coc + pm_fac, prior_ind_coc)
        prior_ind_bills = np.where(
            in_win, prior_ind_bills + pm_exp_eff, prior_ind_bills
        )
    rem_mos = (dc_mos - dc_start_off).astype(np.float64)
    fut_mos = np.maximum(rem_mos - 1.0, 0.0)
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
        prior_coc
        + cur_comb_mo_fac
        + fut_mos * cur_comb_coc
        + prior_bills
        + cur_exp_once,
        6,
    )
    dc_separate_ok = np.round(prior_ind_ex + rem_ind_ex, 6) <= np.round(
        prior_ind_coc
        + cur_mo_fac_ind
        + fut_mos * cur_coc
        + prior_ind_bills
        + cur_ind_exp_once,
        6,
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
    if return_income_flags:
        return (
            dc_mu_couple,
            dc_elect_comb,
            dc_comb_ci_si64,
            dc_eff_comb_inc_ok,
            dc_eff_sep_inc_ok,
        )
    return dc_mu_couple, dc_elect_comb, dc_comb_ci_si64
