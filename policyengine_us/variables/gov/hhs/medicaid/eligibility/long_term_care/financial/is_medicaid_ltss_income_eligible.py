from policyengine_us.model_api import *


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
            mn_va_aa_eff = np.where(st_t == st_vals.MN, 0.0, mn_va_aa)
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
                ft_cur = np.asarray(person("is_full_time_student", tp_yr), dtype=bool)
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
                            ssi_infreq_excl_mask | (st_t == st_vals.MN),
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
                | (st_t == st_vals.NE),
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
                    - mn_va_aa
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
            base_gross_ci = mn_earned + mn_unearned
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
                    | ci_reformed
                    | ind_ci_reformed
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
                    mn_b9_infreq_u,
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
            cur_b12_infreq_u64,
            cur_mn_student_excl64,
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
        ) & (setting == settings.INSTITUTIONAL)
        b11_csma64 = np.zeros(person.count, dtype=np.float64)
        mt_csma64 = np.zeros(person.count, dtype=np.float64)
        ut_csma64 = np.zeros(person.count, dtype=np.float64)
        nd_csma64 = np.zeros(person.count, dtype=np.float64)
        ma_csma64 = np.zeros(person.count, dtype=np.float64)
        mn_csma64 = np.zeros(person.count, dtype=np.float64)
        mo_csma64 = np.zeros(person.count, dtype=np.float64)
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
                b11_mmmna64 = np.minimum(
                    b11_min_m + np.maximum(b11_sh64 - b11_min_m * b11_sh_r, 0.0),
                    b11_max_m,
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
                ut_court64 = _recover_cents(
                    max_(
                        person(
                            "ut_medicaid_ltss_court_ordered_spousal_support", period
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
                            "nd_medicaid_ltss_court_ordered_spousal_support", period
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
                            "ma_medicaid_ltss_court_ordered_spousal_support", period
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
                            "mn_medicaid_ltss_court_ordered_spousal_support", period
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
                            "mo_medicaid_ltss_court_ordered_spousal_support", period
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
            ~cur_b11_ov_active, cur_b11_int_div64 + cur_b12_infreq_u64, 0.0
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
            cur_post_elig_gross64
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
        mt_step1_no_spenddown_ok = np.round(cur_abd_mn_ci, 6) <= np.round(
            float(p.mt.medically_needy.income_level), 6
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
        mt_is_unmarried = np.asarray(person.marital_unit.nb_persons() == 1, dtype=bool)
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
                | mt_step1_no_spenddown_ok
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
        nd_pna64 = np.where(
            nd_short_term,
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
        nd_lump_sum64 = (
            _recover_cents(
                max_(person("nd_medicaid_ltss_nonrecurring_lump_sum_income", period), 0)
            )
            + _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_infrequent_or_irregular_unearned_income", period
                    ),
                    0,
                )
            )
            + _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_infrequent_or_irregular_earned_income", period
                    ),
                    0,
                )
            )
        )
        nd_regular_gross64 = np.maximum(cur_wi_gross_ci - nd_lump_sum64, 0.0)
        nd_guard_raw64 = _recover_cents(
            max_(person("nd_medicaid_ltss_guardian_conservator_fees", period), 0)
        )
        nd_guard64 = np.minimum(
            nd_guard_raw64,
            float(p.nd.medically_needy.guardian_fee_rate) * nd_regular_gross64,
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
        # LTCI is already included in reported gross unearned income per input
        # contract; separate it before applying the <= $15 prior unpaid medical
        # offset so it is neither offset by prior unpaid medical nor double-counted.
        nd_gross_ex_ltci64 = np.maximum(cur_wi_gross_ci - nd_ltci64, 0.0)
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
                    person("nd_medicaid_ltss_prior_unpaid_medical_expenses", period), 0
                )
            ),
            float(p.nd.medically_needy.prior_unpaid_medical_cap),
        )
        nd_remaining_liab64 = (
            np.maximum(nd_non_med_liab64 - nd_prior_med64, 0.0) + nd_ltci64 + nd_va_aa64
        )
        # N.D. Admin. Code § 75-02-02.1-24(5)(b): separate pre-spousal-allowance
        # income ceiling for an institutionalized spouse with a community spouse.
        nd_spousal_ceiling_ok = (~ut_has_cs) | (
            np.round(
                np.maximum(cur_wi_gross_ci - nd_fica64 - nd_pna64 - nd_guard64, 0.0),
                6,
            )
            <= np.round(
                wv_proj_coc64 + cur_mn_exp64 + float(p.nd.medically_needy.income_level),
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
        ma_wh_raw = person("ma_medicaid_ltss_qualifying_salary_withholdings", period)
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
                _recover_cents(person("sstb_self_employment_income", p_eval.this_year)),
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
                    np.maximum(earned_eff64 - _recover_cents(max_(rep_se_raw, 0)), 0.0),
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
            + _round_cent(ma_cur_emp_wages64 * float(p_fica_ma.medicare.rate.employee))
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
                ma_cum_ded_bills64 = np.where(ma_ded_bills64 > 0.0, ma_ded_bills64, 0.0)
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
                        person("ma_medicaid_ltss_six_month_deductible_bills", _pm_ma),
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
                            + np.asarray(_pm_bres, dtype=np.float32).astype(np.float64),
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
                np.asarray(person("is_full_time_student", period.this_year), dtype=bool)
                | np.asarray(
                    person("is_part_time_college_student", period.this_year),
                    dtype=bool,
                )
                | np.asarray(
                    person("medicaid_ltss_is_ssi_regularly_attending_student", period),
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
                    and (_p_r == period.this_year or _p_r.contains(period.this_year))
                    for _bn_r, _p_r in _mn_icth_rec
                )
                if _mn_icth_rt:
                    _mn_icth_exp = np.ones(person.count, dtype=bool)
                else:
                    _sit_ic = getattr(_mn_sim_c, "situation_input", None) or getattr(
                        _mn_sim_c, "_ltss_builder_input", None
                    )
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
                                            if _pe_mn_ic.period(str(_k_ic)).contains(
                                                period.this_year
                                            ):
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
                                    np.tile(_bm_ic, _rep_ic) if _rep_ic > 1 else _bm_ic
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
            ) | np.asarray(person("is_tax_unit_spouse", period.this_year), dtype=bool)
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
                    linked_child_count(person, period.this_year, children=_mn_va_child)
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
            _mn_pid = np.asarray(person("person_id", period.this_year), dtype=np.int64)
            _mn_p1 = np.asarray(person("parent_1_id", period.this_year), dtype=np.int64)
            _mn_p2 = np.asarray(person("parent_2_id", period.this_year), dtype=np.int64)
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
                            float(
                                cur_wi_gross_ci[j] - mn_pna64[j] - mn_non_pers_ded64[j]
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
            + _recover_cents(max_(person("medicaid_ltss_dividend_income", period), 0))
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
                    _recover_cents(max_(person("interest_income", p_chk.this_year), 0))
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
                    _recover_cents(max_(person("medicaid_ltss_ssi_income", p_chk), 0))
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
                                person("mn_medicaid_ltss_rsdi_cola_disregard", p_chk), 0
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
        # 20 CFR § 416.1112(c)(2): $30/quarter irregular/infrequent earned
        # income exclusion in MN transition months (tracking prior quarter use).
        mn_comm_infreq_e64 = np.zeros(person.count, dtype=np.float64)
        if np.any((state == states.MN) & mn_is_admit_or_discharge & ~cur_b11_ov_active):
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
                        "medicaid_ltss_infrequent_or_irregular_earned_income", period
                    ),
                    0,
                )
            )
            mn_comm_infreq_e64 = np.minimum(
                np.minimum(_mn_qe_cur, np.maximum(_mn_qe_cap_cur - _mn_qe_used, 0.0)),
                cur_mn_earned64,
            )
        mn_comm_earned_after_stu64 = np.maximum(
            cur_mn_earned64 - mn_comm_infreq_e64 - cur_mn_student_excl64, 0.0
        )
        mn_comm_earned_net64 = np.maximum(
            0.5 * np.maximum(mn_comm_earned_after_stu64 - 65.0 - mn_comm_irwe64, 0.0)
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
        # Mo. Rev. Stat. § 208.152.11 & MO DSS § 0815.030.05: exclude (a) all
        # earned income of individuals certified eligible for extended
        # employment at a sheltered workshop under ch. 178 (whether earned at
        # the workshop or another employer), (b) tagged sheltered-workshop
        # wages, and (c) institutional subminimum patient-worker wages under
        # FLSA § 14(c) / 29 C.F.R. Part 525 (cited as 29 CFR 529 in MO DSS
        # Manual § 0815.030.05).
        mo_cert_sw_elig = np.asarray(
            person("mo_medicaid_ltss_is_certified_sheltered_workshop_eligible", period),
            dtype=bool,
        )
        mo_pat_worker64 = _recover_cents(
            max_(
                person("mo_medicaid_ltss_patient_worker_subminimum_earnings", period),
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
                                "mo_medicaid_ltss_sheltered_workshop_earnings", period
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
        mo_cec_age_ok = _mo_cec_age_eligible(person, period, branch_name=branch_name)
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
                        person("mo_medicaid_ltss_pre_2024_unwinding_enrolled", _p_mo),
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
                    ) = _abd_mn_month_balance(_p_mo, return_b11_details=True)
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
                        person("medicaid_ltss_has_community_spouse", _p_mo), dtype=bool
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
                                    parameters(_p_mo).gov.abolitions.medicaid_ltss_mmmna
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
                                "medicaid_ltss_community_spouse_countable_income", _p_mo
                            )
                        )
                        _p_csma_calc = np.where(
                            _p_has_cs & (_p_cs_inc >= 0.0),
                            np.maximum(_p_mmmna64 - _p_cs_inc, 0.0),
                            0.0,
                        )
                        _p_made_av = _recover_cents(
                            person(
                                "medicaid_ltss_income_made_available_to_spouse", _p_mo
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
                        person("medicaid_ltss_is_hospital_inpatient", _p_mo), dtype=bool
                    )
                    _p_mo_coc = np.where(_prev_hosp_mo, 0.0, _p_coc64)
                    _p_eff_surplus_for_elig = np.where(_prev_mid, 0.0, _p_mo_surplus)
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

        special_income_eligible = np.where(
            state == states.MD,
            special_income_eligible & md_available_ok,
            special_income_eligible,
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

        return (
            (pathway == pathways.SPECIAL_INCOME)
            & (special_income_eligible | ri_ssi_income_exempt)
        ) | (
            (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
            & (
                (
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
            )
        )
