from policyengine_us.model_api import *


class medicaid_ltss_csra_resource_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets modeled Medicaid LTSS resource threshold"
    definition_period = MONTH
    documentation = (
        "Tests comprehensive LTSS resources derived from each person's "
        "own countable-resource inventory. Texas, Delaware, New Jersey, "
        "Florida, and Colorado use the SSI resource limits (1 TAC 358.323 "
        "and 358.437; DSSM 20100.2.2 and 20300; N.J.A.C. 10:71-4.5(c)-(d); "
        "Fla. Admin. Code Ann. R. 65A-1.712(1) and 65A-1.716(5)(a)1; "
        "10 CCR 2505-10 § 8.100.7.C.2.a); Washington uses its own "
        "resource standard (WAC 182-513-1350). For an applicant with a "
        "community spouse, Texas, Delaware, New Jersey, and post-July 2003 "
        "Washington calculate the initial CSRA as the greater of the "
        "applicable floor or the fixed statutory one-half of the couple's "
        "snapshot resources under 42 USC 1396r-5(c)(1)(A)(ii) and (f)(2)(A), "
        "capped at the federal maximum. Florida allocates the flat federal "
        "maximum (Fla. Admin. Code Ann. R. 65A-1.712(4)(c) and "
        "65A-1.716(5)(c)1), and Colorado allocates the couple's total "
        "countable resources up to the federal maximum at intake (10 CCR "
        "2505-10 § 8.100.7.M.1.a). Texas, Delaware, and New Jersey use the "
        "first-period snapshot; Washington uses the first day of the beginning month "
        "of the most recent continuous period under WAC 182-513-1355(2)-(4). "
        "Washington instead allocates the federal maximum for continuous "
        "periods starting October 1989 through July 2003. For pre-October "
        "1989 periods there is no CSRA: at both initial and continuing "
        "determinations, one-half of the sum of applicant-sole resources "
        "and the full jointly titled balance is tested against the individual limit, "
        "excluding spouse-sole resources. Those ownership balances are "
        "separate leaf inputs because attributed totals do not reveal title. "
        "Both ownership balances must be reported as nonnegative amounts; "
        "their minus-one defaults mark omitted facts and fail this historical "
        "resource screen closed. Explicit zero balances remain valid. "
        "There is a new determination after a break of at least 30 consecutive "
        "days under WAC 182-513-1350(3)(b)(vi)(A). Texas and New Jersey use "
        "the federal minimum as their floor; Delaware's $25,000 state spousal "
        "share (DSSM 20910.10) sits below the federal minimum, which therefore "
        "governs; Washington's state spousal resource standard sits above it. "
        "Initial eligibility tests both spouses' current resources against "
        "the CSRA plus the applicant's resource limit. For periods starting "
        "on or after October 1989, after the eligibility month in the same "
        "continuous LTSS period, set "
        "medicaid_ltss_is_initial_eligibility_determination to false: community "
        "spouse resources are excluded under 42 USC 1396r-5(c)(4), DSSM 20980, "
        "N.J.A.C. 10:71-4.8(a)3, FL ESS §1640.0315, and 10 CCR 2505-10 "
        "§ 8.100.7.M.1. In New Jersey, Florida, Colorado, Ohio, Oregon, "
        "Alabama, Georgia, Indiana, Idaho, Arizona (A.A.C. R9-28-407(B) "
        "and R9-28-410(B)(1)), Tennessee (Tenn. Comp. R. & Regs. "
        "1200-13-20-.08(5)(f) and (n)1-2, formerly (m)1-2; at initial "
        "eligibility 42 USC 1396r-5(c)(2)(B) governs over TennCare's "
        "declined-CSRMA attribution rule, while a community spouse who "
        "declines receipt of transfer funds via "
        "tn_medicaid_ltss_declined_csrma reduces the continuing "
        "transfer-window cap), and "
        "New Mexico (N.M. Admin. Code §§ 8.281.500.11 and 8.281.500.15(B); "
        "pre-September 30, 1989 community-property resource rules under "
        "8.281.500.15(A) are unmodeled), South Dakota (S.D. Admin. R. "
        "67:46:05:30 $2,000 individual limit; 67:46:07:08 transfer window "
        "until redetermination or reapplication, which may occur earlier "
        "than 12 months), Alaska (7 AAC 40.270(a)(1) "
        "$2,000 individual limit; 7 AAC 100.506(c) transfer window until "
        "first redetermination), and Mississippi (23 Miss. Admin. Code "
        "Pt. 103, R. 1.4(C)(1) and 1.7(A)(1) liberalized $4,000 individual "
        "LTC resource limit under 42 USC 1396a(r)(2); Pt. 105, R. "
        "7.2(D)(3) 90-day transfer window), applicant-held protected CSRA "
        "resources awaiting transfer within an active transfer window "
        "(medicaid_ltss_csra_resources_awaiting_transfer, capped at the "
        "modeled CSRA) are disregarded during continuing eligibility before "
        "testing the remaining applicant resources against the individual "
        "limit. In Ohio (Ohio Admin. Code 5160:1-6-04(E)(6)), Oregon, "
        "Alabama (Ala. Admin. Code r. 560-X-25-.16(10)-(11)), Georgia, "
        "Indiana, Idaho, Arizona (A.A.C. R9-28-410(B)(3)), Tennessee "
        "(Tenn. Comp. R. & Regs. 1200-13-20-.08(5)(n)5.(ii) and "
        ".08(5)(l)1.(i)(II), plus independent federal assignment/"
        "incapacity), New Mexico (42 USC 1396r-5(c)(3)), South Dakota "
        "(42 USC 1396r-5(c)(3)), Alaska (42 USC 1396r-5(c)(3)), and "
        "Mississippi (42 USC 1396r-5(c)(3)), setting "
        "medicaid_ltss_community_spouse_refusal_exception to true at initial "
        "eligibility adds the 42 USC 1396r-5(c)(3) support-assignment / "
        "incapacity / undue-hardship exception without overriding an "
        "ordinary CSRA pass, testing the applicant's own resources (or "
        "solely owned/titled resources in Ohio when "
        "oh_medicaid_ltss_solely_owned_countable_resources is supplied) "
        "against the individual limit. Court and "
        "fair-hearing adjustments, resource-hardship overrides, and "
        "detailed state asset exclusions are not modeled. Note on numeric "
        "precision: PolicyEngine Core stores float currency inputs as "
        "IEEE-754 float32, which preserves every cent injectively below "
        "$131,072 (half-ULP < $0.005), where this formula applies exact "
        "cent recovery; for individual resource balances at or above "
        "$131,072 (ULP >= $0.015625), adjacent one-cent inputs such as "
        "$132,000.01/$132,000.02 or $162,660.98/$162,660.99 quantize to "
        "identical float32 bit patterns at input ingestion before formulas "
        "execute, so pairs involving any balance >= $131,072 use symmetric "
        "float32 arithmetic rather than asymmetric one-sided cent recovery."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_2",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-358-323",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/11/2026/06/2026-SSI-Related-Income-Standards-and-Medicare-Premiums.pdf#page=2",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=69",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1350",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1355",
        "https://www.hca.wa.gov/assets/free-or-low-cost/income-standards-20260101.pdf#page=3",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-5",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-712",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://ffic.myflfamilies.com/manual/1630.pdf#page=16",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-3-05.1",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0015",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=329896",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.06",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a1/2026-abd-limits/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-14",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=54",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-407",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/ResourceAssessment.pdf#page=5",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.law.cornell.edu/regulations/south-dakota/ARSD-67-46-05-30",
        "https://sdlegislature.gov/Rules/Administrative/67:46:07:08",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-40.270",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.506",
        "https://www.law.cornell.edu/regulations/mississippi/23-Miss-Code-R-103-1.4",
        "https://www.law.cornell.edu/regulations/mississippi/23-Miss-Code-R-103-1.7",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=24",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        pathway = person("medicaid_ltss_financial_pathway", period)
        pathways = pathway.possible_values
        assistance_unit_size = person("medicaid_ltss_assistance_unit_size", period)
        resources = person("medicaid_ltss_countable_resources", period)

        ssi_resource_limit = parameters(period).gov.ssa.ssi.eligibility.resources.limit
        texas_or_delaware = (state == states.TX) | (state == states.DE)
        transfer_window_state = (
            (state == states.NJ)
            | (state == states.FL)
            | (state == states.CO)
            | (state == states.OH)
            | (state == states.OR)
            | (state == states.AL)
            | (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
            | (state == states.SD)
            | (state == states.AK)
            | (state == states.MS)
            | (state == states.OK)
            | (state == states.KY)
            | (state == states.AR)
        )
        individual_ssi_resource_state = texas_or_delaware | (
            transfer_window_state & (state != states.MS)
        )
        resource_limit = select(
            [
                individual_ssi_resource_state & (assistance_unit_size == 1),
                texas_or_delaware & (assistance_unit_size == 2),
                (state == states.WA) & (assistance_unit_size == 1),
                (state == states.MS) & (assistance_unit_size == 1),
            ],
            [
                ssi_resource_limit.individual,
                ssi_resource_limit.couple,
                p.wa.resources.individual,
                p.ms.resources.individual,
            ],
            default=0,
        )

        def _recover_cents_legacy(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            unique_cent = (
                (rounded.astype(np.float32) == arr32)
                & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
                & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
            )
            return np.where(unique_cent, rounded, arr64)

        resources_cents = person("medicaid_ltss_countable_resources_cents", period)
        has_resources_cents = resources_cents >= 0
        resources64 = where(
            has_resources_cents,
            resources_cents.astype(np.float64) / 100.0,
            _recover_cents(resources),
        )
        resource_limit64 = _recover_cents(resource_limit)
        has_community_spouse = person("medicaid_ltss_has_community_spouse", period)
        # IDAPA 16.03.05.761-.767: when an Idaho non-FSI two-spouse couple
        # uses the shared community-property method for income, both spouses'
        # countable resources must also be evaluated under the 50/50 CP
        # method rather than mixing CP income with SSI-attributed resources.
        id_non_fsi_couple = (
            (state == states.ID)
            & ~has_community_spouse
            & (person.marital_unit.nb_persons() == 2)
        )
        if np.any(id_non_fsi_couple):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_individual_countable_income import (
                _compute_individual_income_and_id_non_fsi_cp,
            )

            _, id_shared_cp_unit = _compute_individual_income_and_id_non_fsi_cp(
                person, period, parameters
            )
            no_cs_resources64 = where(
                id_shared_cp_unit,
                person.marital_unit.sum(resources64) / 2.0,
                resources64,
            )
        else:
            no_cs_resources64 = resources64
        no_community_spouse_eligible = np.round(no_cs_resources64, 6) <= np.round(
            resource_limit64, 6
        )

        def _recover_unique_cent(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            unique_cent = (
                (rounded.astype(np.float32) == arr32)
                & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
                & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
            )
            return np.where(unique_cent, rounded, arr64)

        csra = person("medicaid_ltss_csra", period)
        csra_cents = person("medicaid_ltss_csra_cents", period)
        branch_name = getattr(person.simulation, "branch_name", "default")
        csra_holder = (
            person.get_holder("medicaid_ltss_csra")
            if getattr(person, "simulation", None) is not None
            else None
        )
        direct_csra_period = (
            csra_holder is not None
            and period in csra_holder.get_input_periods(branch_name=branch_name)
        )
        csra_f32 = np.asarray(csra, dtype=np.float32)
        direct_csra_override_mask = np.zeros(person.count, dtype=bool)
        if direct_csra_period:
            # Isolate direct dollar medicaid_ltss_csra overrides per person via
            # medicaid_ltss_csra_explicit_input_marker (populated by
            # preprocess_situation for sparse inputs/axes and set all-True by
            # dense set_input calls), so omitted households preserve statutory
            # CSRA calculations while explicit $0 / -0.0 inputs are honored.
            marker_holder = (
                person.get_holder("medicaid_ltss_csra_explicit_input_marker")
                if getattr(person, "simulation", None) is not None
                else None
            )
            has_marker_for_period = (
                marker_holder is not None
                and period in marker_holder.get_input_periods(branch_name=branch_name)
            )
            if has_marker_for_period:
                direct_csra_override_mask = np.asarray(
                    person("medicaid_ltss_csra_explicit_input_marker", period),
                    dtype=bool,
                )
            else:
                direct_csra_override_mask = np.ones(person.count, dtype=bool)
        csra_reformed = False
        var_fn = None
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            var_obj = person.simulation.tax_benefit_system.variables.get(
                "medicaid_ltss_csra"
            )
            base_obj = _baseline_system.variables.get("medicaid_ltss_csra")
            if var_obj is None or base_obj is None:
                csra_reformed = True
            else:
                var_fn = var_obj.get_formula(period)
                base_fn = base_obj.get_formula(period)
                csra_abolished = False
                try:
                    _ab = parameters(period).gov.abolitions
                    csra_abolished = "medicaid_ltss_csra" in _ab and bool(
                        _ab["medicaid_ltss_csra"]
                    )
                except Exception:
                    pass
                var_end = getattr(var_obj, "end", None)
                base_end = getattr(base_obj, "end", None)
                end_changed = False
                if var_end != base_end:
                    period_start = str(period.start)
                    end_changed = (
                        var_end is not None and str(var_end) < period_start
                    ) != (base_end is not None and str(base_end) < period_start)
                csra_reformed_body = (
                    getattr(var_obj, "is_neutralized", False)
                    or getattr(var_obj, "is_deleted", False)
                    or csra_abolished
                    or end_changed
                    or bool(getattr(var_obj, "adds", None))
                    or bool(getattr(var_obj, "subtracts", None))
                    or (
                        var_fn is not base_fn
                        and (
                            var_fn is None
                            or base_fn is None
                            or getattr(var_fn, "__code__", None)
                            != getattr(base_fn, "__code__", None)
                        )
                    )
                )
                csra_df_mask = np.ones_like(csra, dtype=bool)
                var_df_name = getattr(var_obj, "defined_for", None)
                if var_df_name is not None:
                    csra_df_mask = (
                        np.asarray(
                            person.simulation.calculate(
                                var_df_name, period, map_to="person"
                            ),
                            dtype=np.float64,
                        )
                        > 0
                    )
                csra_reformed = csra_reformed_body
        else:
            csra_df_mask = np.ones_like(csra, dtype=bool)
        csra_abolished = bool(
            parameters(period).gov.abolitions.medicaid_ltss_csra
        ) or bool(getattr(var_obj, "is_neutralized", False))
        has_csra_cents = (
            (csra_cents >= 0)
            & ~direct_csra_override_mask
            & (not csra_abolished)
            & (not csra_reformed)
            & csra_df_mask
        )

        def _resolve_csra_carryover_64(explicit_mask_in):
            fb_arr = np.array(
                person.simulation._cast_formula_result(
                    np.full(csra.shape, var_default), var_obj
                ),
                copy=True,
            )
            up_path = getattr(var_obj, "uprating", None)
            auto_co = bool(
                getattr(
                    person.simulation.tax_benefit_system,
                    "auto_carry_over_input_variables",
                    False,
                )
                and getattr(var_obj, "calculate_output", None) is None
            )
            if csra_holder is not None and (up_path is not None or auto_co):
                def_p = getattr(var_obj, "definition_period", None)
                csra_in_ps = list(
                    csra_holder.get_input_periods(branch_name=branch_name)
                )
                try:
                    from policyengine_core.simulations.simulation import (
                        _latest_input_key as _core_latest_key,
                    )
                except ImportError:

                    def _core_latest_key(p_k, dp):
                        return (p_k.unit == dp, p_k.start, p_k.stop)

                # Match Core's exact two-phase fallback order:
                # 1) Explicit variable.uprating runs first on earlier
                #    definition_period inputs (< period.start), even when
                #    auto_carry_over_input_variables is False and ahead of
                #    compound periods starting at period.start;
                # 2) auto_carry_over_input_variables fills any remaining rows.
                uprate_ps = (
                    sorted(
                        (
                            kp
                            for kp in csra_in_ps
                            if kp.unit == def_p and kp.start < period.start
                        ),
                        key=lambda p_k: _core_latest_key(p_k, def_p),
                        reverse=True,
                    )
                    if up_path is not None
                    else []
                )
                carry_ps = (
                    sorted(
                        (
                            kp
                            for kp in csra_in_ps
                            if kp != period
                            and kp.start <= period.start
                            and kp not in set(uprate_ps)
                        ),
                        key=lambda p_k: _core_latest_key(p_k, def_p),
                        reverse=True,
                    )
                    if auto_co
                    else []
                )
                ordered_phases = [
                    *((kp, True) for kp in uprate_ps),
                    *((kp, False) for kp in carry_ps),
                ]
                if ordered_phases:
                    csra_m_h = person.get_holder(
                        "medicaid_ltss_csra_explicit_input_marker"
                    )
                    csra_m_ps = (
                        set(csra_m_h.get_input_periods(branch_name=branch_name))
                        if csra_m_h is not None
                        else set()
                    )
                    resolved = np.array(explicit_mask_in, dtype=bool, copy=True)
                    for kp, do_uprate in ordered_phases:
                        if np.all(resolved):
                            break
                        kp_vals = csra_holder.get_array(kp, branch_name=branch_name)
                        if kp_vals is None:
                            continue
                        if kp in csra_m_ps:
                            kp_exp = np.asarray(
                                csra_m_h.get_array(kp, branch_name=branch_name),
                                dtype=bool,
                            )
                        elif (
                            getattr(kp, "unit", None) == "year"
                            and kp.first_month in csra_m_ps
                        ):
                            kp_exp = np.asarray(
                                csra_m_h.get_array(
                                    kp.first_month, branch_name=branch_name
                                ),
                                dtype=bool,
                            )
                        else:
                            kp_exp = np.ones(fb_arr.shape, dtype=bool)
                        take = (~resolved) & kp_exp
                        if np.any(take):
                            kp_use = kp_vals
                            if do_uprate and up_path is not None:
                                try:
                                    from policyengine_core.parameters import (
                                        get_parameter as _get_param,
                                    )
                                    from policyengine_core.simulations.simulation import (
                                        _uprating_index_value as _up_idx_val,
                                    )

                                    up_node = _get_param(
                                        person.simulation.tax_benefit_system.parameters,
                                        up_path,
                                    )
                                    v_src = _up_idx_val(up_node, kp.start)
                                    v_dst = _up_idx_val(up_node, period.start)
                                    if (
                                        v_src is not None
                                        and v_dst is not None
                                        and v_src != 0
                                    ):
                                        # Multiply directly on Core's float32
                                        # holder array (matching Core's exact
                                        # `holder.get_array(...) * uprating_factor`
                                        # semantics under NumPy NEP 50).
                                        kp_use = kp_vals * (v_dst / v_src)
                                except Exception:
                                    pass
                            fb_arr = np.where(take, kp_use, fb_arr)
                            resolved = resolved | take
            if getattr(var_obj, "defined_for", None) is not None:
                fb_arr = np.where(csra_df_mask, fb_arr, var_default)
            return _recover_cents_legacy(
                person.simulation._cast_formula_result(fb_arr, var_obj)
            )

        base_csra64 = _recover_cents_legacy(csra)
        if direct_csra_period and np.any(~direct_csra_override_mask):
            var_default = float(getattr(var_obj, "default_value", 0.0))
            var_end = getattr(var_obj, "end", None)
            default_cast64 = (
                _recover_cents_legacy(
                    person.simulation._cast_formula_result(
                        np.full(csra.shape, var_default), var_obj
                    )
                )
                if var_obj is not None
                else np.full_like(base_csra64, var_default, dtype=np.float64)
            )
            if csra_abolished:
                fallback_csra64 = np.zeros_like(base_csra64, dtype=np.float64)
            elif var_end is not None and str(var_end) < str(period.start):
                fallback_csra64 = default_cast64
            elif getattr(var_obj, "defined_for", None) is not None and not np.any(
                csra_df_mask & (~direct_csra_override_mask)
            ):
                fallback_csra64 = default_cast64
            elif var_obj is not None:
                from policyengine_core.simulations.simulation import _formula_simulation

                _csra_tok = _formula_simulation.set(person.simulation)
                try:
                    _csra_raw_fb = person.simulation._run_formula(
                        var_obj, person, period
                    )
                finally:
                    _formula_simulation.reset(_csra_tok)
                if _csra_raw_fb is None:
                    fallback_csra64 = _resolve_csra_carryover_64(
                        direct_csra_override_mask
                    )
                else:
                    if getattr(var_obj, "defined_for", None) is not None:
                        _csra_raw_fb = np.where(csra_df_mask, _csra_raw_fb, var_default)
                    _csra_cast = person.simulation._cast_formula_result(
                        _csra_raw_fb, var_obj
                    )
                    fallback_csra64 = _recover_cents_legacy(_csra_cast)
            else:
                fallback_csra64 = base_csra64
            base_csra64 = where(
                direct_csra_override_mask,
                base_csra64,
                fallback_csra64,
            )
        elif (
            not direct_csra_period
            and getattr(person, "simulation", None) is not None
            and var_obj is not None
            and not csra_abolished
            and var_obj.get_formula(period) is None
            and not getattr(var_obj, "adds", None)
            and not getattr(var_obj, "subtracts", None)
            and getattr(var_obj, "calculate_output", None) is None
            and (
                getattr(var_obj, "end", None) is None
                or str(getattr(var_obj, "end", None)) >= str(period.start)
            )
        ):
            var_default = float(getattr(var_obj, "default_value", 0.0))
            csra_m_h = person.get_holder("medicaid_ltss_csra_explicit_input_marker")
            csra_m_ps = (
                set(csra_m_h.get_input_periods(branch_name=branch_name))
                if csra_m_h is not None
                else set()
            )
            if csra_holder is not None and any(
                kp.start <= period.start and kp in csra_m_ps
                for kp in csra_holder.get_input_periods(branch_name=branch_name)
            ):
                base_csra64 = _resolve_csra_carryover_64(
                    np.zeros(person.count, dtype=bool)
                )
        csra64 = where(
            has_csra_cents,
            csra_cents.astype(np.float64) / 100.0,
            base_csra64,
        )
        # Preserve exact float64 50% CSRA precision when an exact-cent
        # first-institutionalization snapshot override is supplied (above
        # PolicyEngine Core's $131,072 float32 ceiling, e.g., $300,000.10
        # snapshot -> exact $150,000.05 CSRA), unless CSRA is directly supplied.
        first_snapshot_cents = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
            period,
        )
        has_snapshot_cents = first_snapshot_cents >= 0
        federal_range_snapshot_state = (
            (state == states.TX)
            | (state == states.DE)
            | (state == states.NJ)
            | (state == states.OH)
            | (state == states.OR)
            | (state == states.AL)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
            | (state == states.SD)
            | (state == states.OK)
            | (state == states.KY)
            | (state == states.AR)
        )
        csra_floor64 = where(
            state == states.DE,
            float(max(p.de.csra.state_minimum, p.federal.csra.minimum)),
            float(p.federal.csra.minimum),
        )
        exact_snapshot_csra64 = np.minimum(
            np.maximum(
                (first_snapshot_cents.astype(np.float64) / 100.0)
                * float(p.federal.csra.snapshot_share),
                csra_floor64,
            ),
            float(p.federal.csra.maximum),
        )
        nj_pre_1989 = (state == states.NJ) & person(
            "nj_medicaid_ltss_pre_october_1989_institutionalization", period
        )
        sd_pre_1989 = (state == states.SD) & person(
            "sd_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ok_pre_1989 = (state == states.OK) & person(
            "ok_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ky_pre_1989 = (state == states.KY) & person(
            "ky_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ar_pre_1989 = (state == states.AR) & person(
            "ar_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        exact_snapshot_active = (
            has_snapshot_cents
            & federal_range_snapshot_state
            & ~nj_pre_1989
            & ~sd_pre_1989
            & ~ok_pre_1989
            & ~ky_pre_1989
            & ~ar_pre_1989
            & ~has_csra_cents
            & ~direct_csra_override_mask
            & (not csra_reformed)
            & (not csra_abolished)
            & csra_df_mask
        )
        csra64 = where(
            exact_snapshot_active,
            exact_snapshot_csra64,
            csra64,
        )
        tn_declined_csrma64 = where(
            state == states.TN,
            np.minimum(
                np.maximum(
                    _recover_unique_cent(
                        person("tn_medicaid_ltss_declined_csrma", period)
                    ),
                    0.0,
                ),
                csra64,
            ),
            0.0,
        )
        # 7 AAC 100.506(b), (e): Alaska deducts the maximum CSRA plus any
        # additional allowance ordered or authorized under subsection (e).
        ak_additional_csra64 = where(
            state == states.AK,
            np.maximum(
                _recover_cents(
                    person("ak_medicaid_ltss_additional_csra_allowance", period)
                ),
                0.0,
            ),
            0.0,
        )
        effective_csra64 = (
            np.maximum(csra64 - tn_declined_csrma64, 0.0) + ak_additional_csra64
        )
        spouse_resources = person(
            "medicaid_ltss_community_spouse_countable_resources",
            period,
        )
        spouse_resources_cents = person(
            "medicaid_ltss_community_spouse_countable_resources_cents",
            period,
        )
        has_spouse_cents = spouse_resources_cents >= 0
        spouse_resources64 = where(
            has_spouse_cents,
            spouse_resources_cents.astype(np.float64) / 100.0,
            _recover_cents(spouse_resources),
        )
        resources_f32 = np.asarray(resources, dtype=np.float32)
        spouse_resources_f32 = np.asarray(spouse_resources, dtype=np.float32)
        res_r2 = np.round(resources_f32.astype(np.float64), 2)
        sp_r2 = np.round(spouse_resources_f32.astype(np.float64), 2)
        res_unique_cent = (
            (res_r2.astype(np.float32) == resources_f32)
            & (np.round(res_r2 - 0.01, 2).astype(np.float32) != resources_f32)
            & (np.round(res_r2 + 0.01, 2).astype(np.float32) != resources_f32)
        )
        sp_unique_cent = (
            (sp_r2.astype(np.float32) == spouse_resources_f32)
            & (np.round(sp_r2 - 0.01, 2).astype(np.float32) != spouse_resources_f32)
            & (np.round(sp_r2 + 0.01, 2).astype(np.float32) != spouse_resources_f32)
        )
        both_exact_init = (has_resources_cents | res_unique_cent) & (
            has_spouse_cents | sp_unique_cent
        )
        any_init_cents = has_resources_cents | has_spouse_cents
        current_couple_resources = where(
            both_exact_init,
            resources64 + spouse_resources64,
            where(
                any_init_cents,
                np.round(
                    where(
                        has_resources_cents,
                        resources64,
                        resources_f32.astype(np.float64),
                    )
                    + where(
                        has_spouse_cents,
                        spouse_resources64,
                        spouse_resources_f32.astype(np.float64),
                    ),
                    2,
                ),
                (resources_f32 + spouse_resources_f32).astype(np.float64),
            ),
        )
        is_initial_determination = person(
            "medicaid_ltss_is_initial_eligibility_determination", period
        )
        co_prior_award = person("co_medicaid_ltss_prior_csra_award", period)
        transfer_cap64 = where(
            state == states.CO,
            where(
                co_prior_award >= 0,
                _recover_cents(co_prior_award),
                _recover_cents(p.federal.csra.maximum),
            ),
            effective_csra64,
        )
        raw_awaiting_transfer = person(
            "medicaid_ltss_csra_resources_awaiting_transfer", period
        )
        awaiting_transfer_cents = person(
            "medicaid_ltss_csra_resources_awaiting_transfer_cents", period
        )
        has_awaiting_cents = awaiting_transfer_cents >= 0
        awaiting_transfer_raw64 = where(
            has_awaiting_cents,
            awaiting_transfer_cents.astype(np.float64) / 100.0,
            _recover_cents(raw_awaiting_transfer),
        )
        awaiting_transfer = where(
            transfer_window_state,
            np.minimum(
                np.maximum(awaiting_transfer_raw64, 0.0),
                transfer_cap64,
            ),
            0.0,
        )
        # Preserve exact float32 cancellation when either operand exceeds
        # $131,072 (half_ulp >= 0.005) rather than cent-recovering only one
        # side of the subtraction (e.g. $132,000.03 - $130,000.03 = $2,000),
        # unless exact-cent integer overrides are supplied.
        # Preserve Batch 4's exact legacy float32/float64 behavior when neither
        # operand uses an exact-cent integer override, and use exact float64
        # cents (preserving exact transfer_cap64) whenever either override is
        # supplied.
        legacy_csra64 = base_csra64
        legacy_tn_declined64 = where(
            state == states.TN,
            np.minimum(
                np.maximum(
                    _recover_unique_cent(
                        person("tn_medicaid_ltss_declined_csrma", period)
                    ),
                    0.0,
                ),
                legacy_csra64,
            ),
            0.0,
        )
        legacy_effective_csra64 = (
            np.maximum(legacy_csra64 - legacy_tn_declined64, 0.0) + ak_additional_csra64
        )
        legacy_transfer_cap64 = where(
            state == states.CO,
            where(
                co_prior_award >= 0,
                _recover_cents_legacy(co_prior_award),
                _recover_cents_legacy(p.federal.csra.maximum),
            ),
            legacy_effective_csra64,
        )
        legacy_awaiting_transfer = where(
            transfer_window_state,
            np.minimum(
                np.maximum(_recover_cents_legacy(raw_awaiting_transfer), 0.0),
                legacy_transfer_cap64,
            ),
            0.0,
        )
        resources_f32 = np.asarray(resources, dtype=np.float32)
        awaiting_f32 = where(
            transfer_window_state,
            np.minimum(
                np.maximum(np.asarray(raw_awaiting_transfer, dtype=np.float32), 0.0),
                np.asarray(legacy_transfer_cap64, dtype=np.float32),
            ),
            np.float32(0.0),
        )
        legacy_both_cent_injective = (
            0.5 * np.spacing(np.abs(resources_f32)).astype(np.float64) < 0.005
        ) & (0.5 * np.spacing(np.abs(awaiting_f32)).astype(np.float64) < 0.005)
        legacy_continuing = np.maximum(
            where(
                legacy_both_cent_injective,
                _recover_cents_legacy(resources) - legacy_awaiting_transfer,
                resources_f32.astype(np.float64) - awaiting_f32.astype(np.float64),
            ),
            0.0,
        )
        # Only let an exact-cent snapshot or CSRA override switch continuing
        # arithmetic out of legacy float32 cancellation when the exact cap is
        # actually active and binding on the awaiting-transfer amount.
        csra_or_snapshot_caps_awaiting = (exact_snapshot_active | has_csra_cents) & (
            (awaiting_transfer_raw64 > transfer_cap64)
            | (awaiting_transfer_raw64 > legacy_transfer_cap64)
        )
        any_continuing_cents = (
            has_resources_cents | has_awaiting_cents | csra_or_snapshot_caps_awaiting
        )
        continuing_applicant_resources = where(
            any_continuing_cents,
            np.maximum(resources64 - awaiting_transfer, 0.0),
            legacy_continuing,
        )
        spousal_refusal_state = (
            (state == states.OH)
            | (state == states.OR)
            | (state == states.AL)
            | (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
            | (state == states.SD)
            | (state == states.AK)
            | (state == states.MS)
            | (state == states.OK)
            | (state == states.KY)
            | (state == states.AR)
        )
        spousal_refusal_exception = spousal_refusal_state & person(
            "medicaid_ltss_community_spouse_refusal_exception", period
        )
        oh_solely_owned = person(
            "oh_medicaid_ltss_solely_owned_countable_resources", period
        )
        refusal_tested_resources = where(
            (state == states.OH) & (oh_solely_owned >= 0),
            _recover_cents(oh_solely_owned),
            resources64,
        )
        # Under 42 USC 1396r-5(c)(2)(B), only combined resources exceeding the
        # statutory CSRA computed under § (f)(2)(A) are attributable to the
        # institutionalized spouse at initial eligibility (see conflict
        # us-tn:medicaid-ltss-declined-csrma-initial-attribution); a declined
        # CSRMA only reduces the continuing transfer-window cap (transfer_cap64).
        ordinary_initial_eligible = np.round(current_couple_resources, 6) <= np.round(
            csra64 + ak_additional_csra64 + resource_limit64, 6
        )
        initial_community_spouse_eligible = ordinary_initial_eligible | (
            spousal_refusal_exception
            & (np.round(refusal_tested_resources, 6) <= np.round(resource_limit64, 6))
        )
        community_spouse_eligible = (assistance_unit_size == 1) & where(
            is_initial_determination,
            initial_community_spouse_eligible,
            np.round(continuing_applicant_resources, 6)
            <= np.round(resource_limit64, 6),
        )
        start_year = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_year", period
        )
        start_month = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_month", period
        )
        onset = start_year * 100 + start_month
        valid_onset = (
            (start_year >= 1)
            & (start_month >= 1)
            & (start_month <= 12)
            & (onset <= period.start.year * 100 + period.start.month)
        )
        # WAC 182-513-1355(2)(a) counts one-half of the sum of applicant-sole
        # resources and the full joint balance, excluding spouse-sole resources. This
        # rule continues for pre-1989 periods at redeterminations as well.
        solely_owned = person(
            "wa_medicaid_ltss_solely_owned_countable_resources", period
        )
        jointly_owned = person(
            "wa_medicaid_ltss_jointly_owned_countable_resources", period
        )
        ownership_facts_valid = (solely_owned >= 0) & (jointly_owned >= 0)
        pre_1989_resources = (
            solely_owned + jointly_owned
        ) * p.wa.csra.pre_1989_resource_share
        community_spouse_eligible = where(
            (state == states.WA) & (onset < p.wa.csra.maximum_regime_start),
            (assistance_unit_size == 1)
            & ownership_facts_valid
            & (pre_1989_resources <= resource_limit),
            community_spouse_eligible,
        ) & ((state != states.WA) | valid_onset)
        # ARSD 67:46:05:42(4), OK/KY/AR pre-1989 rules & 42 USC 1396r-5
        # effective-date note: continuous stays beginning before September 30,
        # 1989 test only the applicant's own countable resources against the
        # individual limit.
        community_spouse_eligible = where(
            sd_pre_1989 | ok_pre_1989 | ky_pre_1989 | ar_pre_1989,
            (assistance_unit_size == 1) & no_community_spouse_eligible,
            community_spouse_eligible,
        )
        modeled_pathway = pathway != pathways.UNMODELED

        return modeled_pathway & where(
            has_community_spouse,
            community_spouse_eligible,
            no_community_spouse_eligible,
        )
