from policyengine_us.model_api import *


class medicaid_ltss_individual_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS countable income under an individual budget"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Computes each person's individual income budget independently of "
        "the assistance-unit election. Delaware applies the $20 general "
        "exclusion to non-needs-based unearned income first, then carries "
        "the unused exclusion to earnings before deducting $65 and "
        "qualifying impairment-related work expenses, then counting "
        "half the earnings remainder (DSSM 20200.2(f), 20240.1 and "
        "20240.3; 20 CFR 416.1112(c)(4)-(7)). "
        "Applicants with a community spouse receive only the eligible "
        "$20 exclusion (DSSM 20990). Washington removes representable "
        "WAC 182-513-1340 source exclusions before the SIL comparison "
        "and income budget. Texas uses income remaining outside the "
        "qualified income trust, excluding qualifying interest and dividends "
        "under MEPD E-3331.1 and E-3331.2. New Jersey evaluates gross income "
        "remaining outside a qualified income trust without N.J.A.C. "
        "10:71-5.3 exclusions (N.J.A.C. 10:71-5.6(d)1). Florida evaluates "
        "gross income remaining outside a qualified income trust after "
        "excluding interest and dividends on countable and federally "
        "excluded resources (Fla. Admin. Code Ann. R. 65A-1.713(2)(e); "
        "DCF ESS §1840.1000). Colorado evaluates gross income remaining "
        "outside a valid Income Trust without SSI exclusions, excluding "
        "long-term care insurance benefit receipts (10 CCR 2505-10 "
        "§ 8.100.7.A.1 and § 8.100.7.C.3). Ohio (Ohio Admin. Code "
        "5160:1-6-03.1(H)(1)) and Alabama (Ala. Admin. Code r. "
        "560-X-25-.10(3) and .16(2)(e)) evaluate gross income remaining "
        "outside a QIT without SSI disregards or investment exclusions, "
        "excluding Veterans Affairs Aid and Attendance payments reported in "
        "medicaid_ltss_va_aid_and_attendance_income (20 CFR 416.1103(b)(1)). "
        "Oregon evaluates gross income remaining outside a valid all-income "
        "Income Cap Trust after excluding bank-account and security interest "
        "and dividends (OAR 461-145-0030(4), 461-145-0108(1)(a), "
        "461-155-0250(2)) and VA Aid and Attendance payments (OAR "
        "461-145-0580). Under the federal statute-first rule (42 USC "
        "1396a(a)(10)(A)(ii)(V) and 1396b(f)(4)(C)), "
        "Georgia (GA DHS Medicaid Policy Manual §§ 2407, 2499, and 2510), "
        "Indiana (405 IAC 2-1.1-5(g) and 2-3-29), and Idaho (IDAPA "
        "16.03.05.720, .763-.764, and .872.02) evaluate gross income "
        "remaining outside a QIT without 42 USC 1382a(b) disregards or "
        "countable-resource interest/dividend exclusions above the 300% "
        "federal gross ceiling, excluding non-income VA Aid and Attendance "
        "and Housebound allowances reported in "
        "medicaid_ltss_va_aid_and_attendance_income (20 CFR "
        "416.1103(b)(1); GA § 2499; Indiana Medicaid PM 2840.10.10; IDAPA "
        "16.03.05.720.04(c)). "
        "Indiana also excludes separately reported SSI receipts "
        "(medicaid_ltss_ssi_income) under 405 IAC 2-1.1-5(g). Qualifying "
        "Nazi persecution restitution payments (Pub. L. 103-286 § 1(a); "
        "GA § 2499; Indiana Medicaid PM 3400 p. 30; Idaho IDAPA "
        "16.03.05.720) and already-reduced $90 VA nursing-facility "
        "pensions (38 USC 5503(d); Indiana Medicaid PM 2800 p. 32) "
        "reported in medicaid_ltss_excluded_non_income are excluded across "
        "Georgia, Indiana, and Idaho. In Idaho, because 42 USC "
        "1396r-5(b)(2) governs post-eligibility income attribution, a "
        "married institutional applicant budgeted as an individual "
        "(whether with a community spouse or a spouse institutionalized "
        "elsewhere) may use the community-property method under IDAPA "
        "16.03.05.761 and .763-.766 when an over-cap spouse elects it "
        "with spouse community income explicitly supplied "
        "(medicaid_ltss_community_spouse_countable_income >= 0), "
        "attributing half of the couple's combined pre-QIT community "
        "income plus the applicant's substantiated legally separate income "
        "(medicaid_ltss_applicant_separate_income) and then deducting any "
        "valid Miller Trust deposit (IDAPA 16.03.05.872.02) before testing "
        "against the 300% SSI special income limit. When both spouses in "
        "a modeled non-FSI institutional marital unit have no SSI receipt "
        "and one spouse elects CP, IDAPA 16.03.05.761 extends the shared "
        "CP budget to the other institutionalized spouse (even if under "
        "cap or omitting reciprocal spouse income); if either spouse in "
        "a non-FSI couple receives SSI, IDAPA 16.03.05.762 mandates the "
        "SSI method and precludes CP budgeting."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/e-3300-sources-unearned-income",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=9",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=10",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=5",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-5-6",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=35",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.1",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0030",
        "https://www.oregon.gov/odhs/rules-policy/ssprules/ssp-31-2026.pdf#page=21",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0580",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.10",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2499/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://www.in.gov/dA/0080ff1385/Medicaid_PM_2800.pdf?language_id=1#page=32",
        "https://www.govinfo.gov/content/pkg/STATUTE-108/pdf/STATUTE-108-Pg1450.pdf#page=1",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56",
    )

    def formula_2026_01_01(person, period, parameters):
        return _compute_individual_income_and_id_non_fsi_cp(person, period, parameters)[
            0
        ]


def _compute_individual_income_and_id_non_fsi_cp(person, period, parameters):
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

    ssi_exclusions = parameters(period).gov.ssa.ssi.income.exclusions
    state = person.household("state_code", period)
    states = state.possible_values
    branch_name = getattr(person.simulation, "branch_name", "default")
    year = period.this_year
    tbs_vars = (
        person.simulation.tax_benefit_system.variables
        if getattr(person, "simulation", None) is not None
        else {}
    )

    def _has_direct_input(var_name, target_period):
        if getattr(person, "simulation", None) is None:
            return False
        holder = person.get_holder(var_name)
        if holder is None:
            return False
        return target_period in holder.get_input_periods(branch_name=branch_name)

    def _is_unmodified_baseline(var_name, target_period):
        if getattr(person, "simulation", None) is None:
            return False
        from policyengine_us.system import system as _baseline_system

        var_obj = person.simulation.tax_benefit_system.variables.get(var_name)
        base_obj = _baseline_system.variables.get(var_name)
        if var_obj is None or base_obj is None:
            return False
        if getattr(var_obj, "is_neutralized", False) or getattr(
            var_obj, "is_deleted", False
        ):
            return False
        try:
            abolitions = parameters(target_period).gov.abolitions
            if var_name in abolitions and bool(abolitions[var_name]):
                return False
        except Exception:
            pass
        var_end = getattr(var_obj, "end", None)
        base_end = getattr(base_obj, "end", None)
        if var_end != base_end and (
            var_end is not None and str(var_end) < str(target_period.start)
        ) != (base_end is not None and str(base_end) < str(target_period.start)):
            return False
        if getattr(var_obj, "defined_for", None) != getattr(
            base_obj, "defined_for", None
        ):
            return False
        if getattr(var_obj, "default_value", None) != getattr(
            base_obj, "default_value", None
        ):
            return False
        var_fn = var_obj.get_formula(target_period)
        base_fn = base_obj.get_formula(target_period)
        if var_fn is not base_fn:
            if (
                var_fn is None
                or base_fn is None
                or getattr(var_fn, "__code__", None)
                != getattr(base_fn, "__code__", None)
            ):
                return False
        if getattr(var_obj, "adds", None) != getattr(base_obj, "adds", None):
            return False
        if getattr(var_obj, "subtracts", None) != getattr(base_obj, "subtracts", None):
            return False
        return True

    def _exact_annual_64(var_name):
        val = _recover_cents(person(var_name, year))
        if _has_direct_input(var_name, year) or not _is_unmodified_baseline(
            var_name, year
        ):
            return val
        var_obj = tbs_vars.get(var_name)
        adds_list = getattr(var_obj, "adds", None) if var_obj is not None else None
        if (
            var_obj is not None
            and var_obj.get_formula(year) is None
            and adds_list
            and isinstance(adds_list, (list, tuple))
            and not getattr(var_obj, "subtracts", None)
        ):
            tot = np.zeros_like(val, dtype=np.float64)
            for sub_name in adds_list:
                if sub_name in tbs_vars:
                    tot = tot + _exact_annual_64(sub_name)
                else:
                    tot = tot + float(
                        person.simulation.tax_benefit_system.parameters.get_child(
                            sub_name
                        )(year)
                    )
            return tot
        return val

    earned = _recover_cents(person("medicaid_ltss_qit_adjusted_earned_income", period))
    unearned = _recover_cents(
        person("medicaid_ltss_qit_adjusted_unearned_income", period)
    )
    gross_earned_f64 = _recover_cents(
        max_(person("medicaid_ltss_gross_earned_income", period), 0)
    )
    gross_unearned_f64 = _recover_cents(
        max_(person("medicaid_ltss_gross_unearned_income", period), 0)
    )
    # Preserve exact float64 annual/12 arithmetic before QIT subtraction
    # across all non-Delaware states so mixed annual earned + unearned
    # streams (e.g., $1,202 wages + $35,783.56 pension - $100.13 QIT =
    # exact $2,982) do not pick up dual float32 division rounding error.
    in_direct_earned_override = (
        _has_direct_input("medicaid_ltss_gross_earned_income", period)
        or _has_direct_input("medicaid_ltss_qit_adjusted_earned_income", period)
        or not _is_unmodified_baseline("medicaid_ltss_gross_earned_income", period)
        or not _is_unmodified_baseline(
            "medicaid_ltss_qit_adjusted_earned_income", period
        )
    )
    in_direct_unearned_override = (
        _has_direct_input("medicaid_ltss_gross_unearned_income", period)
        or _has_direct_input("medicaid_ltss_qit_adjusted_unearned_income", period)
        or not _is_unmodified_baseline("medicaid_ltss_gross_unearned_income", period)
        or not _is_unmodified_baseline(
            "medicaid_ltss_qit_adjusted_unearned_income", period
        )
    )
    f64_annual_state = state != states.DE
    in_used_annual_earned = (
        f64_annual_state
        & (person("medicaid_ltss_reported_gross_earned_income", period) == -1)
        & (not in_direct_earned_override)
    )
    in_used_annual_unearned = (
        f64_annual_state
        & (person("medicaid_ltss_reported_gross_unearned_income", period) == -1)
        & (not in_direct_unearned_override)
    )
    batch3_state = (state == states.GA) | (state == states.IN) | (state == states.ID)

    def _month_scoped_batch3(var_name, raw_values):
        sim = getattr(person, "simulation", None)
        if sim is not None:
            v_obj = sim.tax_benefit_system.variables.get(var_name)
            if v_obj is not None and (
                v_obj.get_formula(period) is not None
                or getattr(v_obj, "adds", None) is not None
                or getattr(v_obj, "subtracts", None) is not None
            ):
                return raw_values
        holder = person.get_holder(var_name) if sim is not None else None
        input_periods = (
            holder.get_input_periods(branch_name=branch_name)
            if holder is not None
            else ()
        )
        if period in input_periods or period.this_year in input_periods:
            return raw_values
        return where(batch3_state, np.zeros_like(raw_values), raw_values)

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

    def _ssi_direct_override_mask(var_name, target_period):
        n_people = len(earned)
        if not _is_unmodified_baseline(var_name, target_period):
            return np.ones(n_people, dtype=bool)
        if not _has_direct_input(var_name, target_period):
            return np.zeros(n_people, dtype=bool)
        sim = getattr(person, "simulation", None)
        holder = person.get_holder(var_name) if sim is not None else None
        if holder is None:
            return np.zeros(n_people, dtype=bool)
        arr = holder.get_array(target_period, branch_name=branch_name)
        arr_np = (
            np.asarray(arr, dtype=np.float64)
            if arr is not None
            else np.zeros(n_people, dtype=np.float64)
        )
        cur = sim
        anc_branches = []
        while cur is not None:
            b = getattr(cur, "branch_name", "default")
            if b not in anc_branches:
                anc_branches.append(b)
            cur = getattr(cur, "parent_branch", None)
        for anc_b in anc_branches:
            if (
                anc_b != "default"
                and holder._get_array_from_storage(target_period, anc_b) is not None
            ):
                return np.ones(n_people, dtype=bool)
        recorded_set = getattr(holder, "_ltss_set_inputs", None)
        if recorded_set:
            for anc_b in anc_branches:
                if (anc_b, target_period) in recorded_set:
                    return np.ones(n_people, dtype=bool)
        sit_people = (
            sim.situation_input.get("people", {})
            if isinstance(getattr(sim, "situation_input", None), dict)
            else {}
        )
        person_ids = list(getattr(person, "ids", ()))
        if len(person_ids) == n_people and sit_people:
            from policyengine_core import periods as pe_periods

            default_in_p = None
            raw_def = getattr(sim, "default_input_period", None)
            if raw_def is not None:
                try:
                    default_in_p = pe_periods.period(str(raw_def))
                except Exception:
                    default_in_p = None
            base_keys = list(sit_people.keys())
            n_base = len(base_keys)
            is_axes_expanded = (
                n_base > 0
                and n_people >= n_base
                and n_people % n_base == 0
                and all(
                    person_ids[i] == f"{base_keys[i % n_base]}{i // n_base}"
                    for i in range(n_people)
                )
            )
            mask = np.zeros(n_people, dtype=bool)
            any_sit = False
            for idx, pid in enumerate(person_ids):
                orig_pid = base_keys[idx % n_base] if is_axes_expanded else pid
                p_data = sit_people.get(orig_pid)
                if not isinstance(p_data, dict) or var_name not in p_data:
                    continue
                v_in = p_data.get(var_name)
                if v_in is None:
                    continue
                if isinstance(v_in, dict):
                    for k, val in v_in.items():
                        if val is None:
                            continue
                        try:
                            pk = pe_periods.period(str(k))
                        except Exception:
                            continue
                        if pk == target_period or (
                            target_period.unit == YEAR
                            and pk.unit == YEAR
                            and pk.start.year == target_period.start.year
                        ):
                            mask[idx] = True
                            any_sit = True
                            break
                elif default_in_p is not None and (
                    default_in_p == target_period
                    or (
                        target_period.unit == YEAR
                        and default_in_p.unit == YEAR
                        and default_in_p.start.year == target_period.start.year
                    )
                ):
                    mask[idx] = True
                    any_sit = True
            if is_axes_expanded:
                axes = sim.situation_input.get("axes")
                if isinstance(axes, (list, tuple)):
                    for ax_group in axes:
                        if not isinstance(ax_group, (list, tuple)):
                            continue
                        for ax in ax_group:
                            if isinstance(ax, dict) and ax.get("name") == var_name:
                                ax_p_raw = ax.get("period") or raw_def
                                try:
                                    ax_p = pe_periods.period(str(ax_p_raw))
                                except Exception:
                                    ax_p = None
                                if ax_p is not None and (
                                    ax_p == target_period
                                    or (
                                        target_period.unit == YEAR
                                        and ax_p.unit == YEAR
                                        and ax_p.start.year == target_period.start.year
                                    )
                                ):
                                    ax_idx = int(ax.get("index", 0))
                                    if 0 <= ax_idx < n_base:
                                        mask[ax_idx::n_base] = True
                                        any_sit = True
            if any_sit:
                omitted = ~mask
                default_val = holder.variable.default_value
                if np.any(omitted) and np.any(arr_np[omitted] != default_val):
                    return np.ones(n_people, dtype=bool)
                return mask
            return np.ones(n_people, dtype=bool)
        arr_f32 = (
            np.asarray(arr, dtype=np.float32)
            if arr is not None
            else np.zeros(n_people, dtype=np.float32)
        )
        return (arr_f32 != 0.0) | (~np.signbit(arr_f32))

    if np.any(in_used_annual_earned):
        earned_sources = parameters(year).gov.ssa.ssi.income.sources.earned
        all_earned_vars = all(source in tbs_vars for source in earned_sources)
        p_se = parameters(year).gov.irs.self_employment
        nese_factor = 1.0 - 0.5 * (
            float(p_se.rate.social_security) + float(p_se.rate.medicare)
        )
        se_source_names = {
            "self_employment_income",
            "sstb_self_employment_income",
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        }
        raw_earned_sum = np.zeros_like(earned, dtype=np.float64)
        non_se_sum = np.zeros_like(earned, dtype=np.float64)
        se_sum = np.zeros_like(earned, dtype=np.float64)
        for source in earned_sources:
            val = (
                _exact_annual_64(source)
                if source in tbs_vars
                else np.full_like(
                    earned,
                    float(
                        person.simulation.tax_benefit_system.parameters.get_child(
                            source
                        )(year)
                    ),
                    dtype=np.float64,
                )
            )
            raw_earned_sum = raw_earned_sum + val
            if source in se_source_names:
                se_sum = se_sum + val
            else:
                non_se_sum = non_se_sum + val
        for extra_se_source in (
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        ):
            if extra_se_source not in earned_sources and extra_se_source in tbs_vars:
                se_sum = se_sum + _exact_annual_64(extra_se_source)
        wages_for_fica = np.maximum(_exact_annual_64("employment_income"), 0.0)
        fica_pretax_sources = parameters(
            year
        ).gov.irs.gross_income.fica_pre_tax_contributions
        fica_pretax_sum = np.zeros_like(earned, dtype=np.float64)
        for pt_src in fica_pretax_sources:
            if pt_src in tbs_vars:
                fica_pretax_sum = fica_pretax_sum + _exact_annual_64(pt_src)
        pretax_for_fica = np.maximum(fica_pretax_sum, 0.0)
        pretax_offset = np.minimum(wages_for_fica, pretax_for_fica)
        nese_se_sum = np.where(
            se_sum > 0.0,
            se_sum * nese_factor,
            se_sum,
        )
        batch3_earned_sum = non_se_sum + nese_se_sum
        if "employment_income" in earned_sources:
            raw_earned_sum = raw_earned_sum - pretax_offset
            batch3_earned_sum = batch3_earned_sum - pretax_offset
        selected_earned_sum = where(batch3_state, batch3_earned_sum, raw_earned_sum)
        ssi_e_override_mask = _ssi_direct_override_mask("ssi_earned_income", year)
        ssi_e_any_overridden = bool(np.any(ssi_e_override_mask))
        if all_earned_vars or ssi_e_any_overridden:
            try:
                ssi_e_val = _recover_cents(person("ssi_earned_income", year))
            except AttributeError:
                ssi_e_val = selected_earned_sum
                _sh = getattr(person.simulation, "_store_history", None)
                if _sh is not None:
                    from policyengine_core.data_storage.store_history import (
                        next_sequence_number,
                    )

                    _sh.record_store("ssi_earned_income", year, next_sequence_number())
        else:
            ssi_e_val = selected_earned_sum
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store("ssi_earned_income", year, next_sequence_number())
        in_gross_earned = np.maximum(
            where(ssi_e_override_mask, ssi_e_val, selected_earned_sum)
            / float(MONTHS_IN_YEAR),
            0.0,
        )
        gross_earned_f64 = where(
            in_used_annual_earned, in_gross_earned, gross_earned_f64
        )
        in_e_dep = np.minimum(
            np.maximum(
                _recover_unique_cent(
                    max_(
                        _month_scoped_batch3(
                            "medicaid_ltss_earned_income_deposited_to_qit",
                            person(
                                "medicaid_ltss_earned_income_deposited_to_qit", period
                            ),
                        ),
                        0,
                    )
                )
                - _recover_unique_cent(
                    max_(
                        _month_scoped_batch3(
                            "medicaid_ltss_exempt_earned_income_deposited_to_qit",
                            person(
                                "medicaid_ltss_exempt_earned_income_deposited_to_qit",
                                period,
                            ),
                        ),
                        0,
                    )
                ),
                0.0,
            ),
            in_gross_earned,
        )
        e_covered = np.minimum(
            _recover_unique_cent(
                max_(person("medicaid_ltss_qit_covered_earned_income", period), 0)
            ),
            in_gross_earned,
        )
        e_covered_dep = np.minimum(
            _recover_unique_cent(
                max_(
                    person("medicaid_ltss_qit_covered_earned_income_deposited", period),
                    0,
                )
            ),
            np.minimum(e_covered, in_e_dep),
        )
        e_opening_month = person(
            "tx_medicaid_ltss_qit_opening_month_exclusion_applies", period
        )
        e_additional = where(e_opening_month, e_covered - e_covered_dep, 0.0)
        e_no_qit = (
            person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
            | person("or_medicaid_ltss_income_trust_invalid", period)
            | (state == states.WA)
            | (state == states.CO)
        )
        earned = where(
            in_used_annual_earned,
            where(
                e_no_qit,
                in_gross_earned,
                np.maximum(in_gross_earned - in_e_dep - e_additional, 0.0),
            ),
            earned,
        )
    if np.any(in_used_annual_unearned):
        unearned_sources = parameters(year).gov.ssa.ssi.income.sources.unearned
        in_unearned_sum = np.zeros_like(unearned, dtype=np.float64)
        for source in unearned_sources:
            val = (
                _exact_annual_64(source)
                if source in tbs_vars
                else np.full_like(
                    unearned,
                    float(
                        person.simulation.tax_benefit_system.parameters.get_child(
                            source
                        )(year)
                    ),
                    dtype=np.float64,
                )
            )
            in_unearned_sum = in_unearned_sum + np.maximum(val, 0.0)
        ssi_u_override_mask = _ssi_direct_override_mask("ssi_unearned_income", year)
        ssi_u_val = _recover_cents(person("ssi_unearned_income", year))
        in_gross_unearned = np.maximum(
            where(ssi_u_override_mask, ssi_u_val, in_unearned_sum)
            / float(MONTHS_IN_YEAR),
            0.0,
        )
        gross_unearned_f64 = where(
            in_used_annual_unearned, in_gross_unearned, gross_unearned_f64
        )
        in_u_dep = np.minimum(
            np.maximum(
                _recover_unique_cent(
                    max_(
                        _month_scoped_batch3(
                            "medicaid_ltss_unearned_income_deposited_to_qit",
                            person(
                                "medicaid_ltss_unearned_income_deposited_to_qit", period
                            ),
                        ),
                        0,
                    )
                )
                - _recover_unique_cent(
                    max_(
                        _month_scoped_batch3(
                            "medicaid_ltss_exempt_unearned_income_deposited_to_qit",
                            person(
                                "medicaid_ltss_exempt_unearned_income_deposited_to_qit",
                                period,
                            ),
                        ),
                        0,
                    )
                ),
                0.0,
            ),
            in_gross_unearned,
        )
        u_covered = np.minimum(
            _recover_unique_cent(
                max_(person("medicaid_ltss_qit_covered_unearned_income", period), 0)
            ),
            in_gross_unearned,
        )
        u_covered_dep = np.minimum(
            _recover_unique_cent(
                max_(
                    person(
                        "medicaid_ltss_qit_covered_unearned_income_deposited",
                        period,
                    ),
                    0,
                )
            ),
            np.minimum(u_covered, in_u_dep),
        )
        u_opening_month = person(
            "tx_medicaid_ltss_qit_opening_month_exclusion_applies", period
        )
        u_additional = where(u_opening_month, u_covered - u_covered_dep, 0.0)
        u_no_qit = (
            person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
            | person("co_medicaid_ltss_income_trust_invalid", period)
            | person("or_medicaid_ltss_income_trust_invalid", period)
            | (state == states.WA)
        )
        unearned = where(
            in_used_annual_unearned,
            where(
                u_no_qit,
                in_gross_unearned,
                np.maximum(in_gross_unearned - in_u_dep - u_additional, 0.0),
            ),
            unearned,
        )
    needs_based = _recover_cents(
        person("medicaid_ltss_qit_adjusted_needs_based_income", period)
    )
    unearned_disregard = np.minimum(
        np.maximum(unearned - needs_based, 0.0), float(ssi_exclusions.general)
    )
    unused_general_disregard = np.maximum(
        float(ssi_exclusions.general) - unearned_disregard, 0.0
    )
    impairment_expenses = _recover_cents(
        person("medicaid_ltss_excluded_impairment_related_work_expenses", period)
    )
    countable_earned = np.maximum(
        earned
        - unused_general_disregard
        - float(ssi_exclusions.earned)
        - impairment_expenses,
        0.0,
    ) * (1.0 - float(ssi_exclusions.earned_share))
    ordinary_budget = unearned - unearned_disregard + countable_earned
    gross = earned + unearned
    community_spouse_budget = gross - np.minimum(
        np.maximum(gross - needs_based, 0.0), float(ssi_exclusions.general)
    )
    delaware_budget = where(
        person("medicaid_ltss_has_community_spouse", period),
        community_spouse_budget,
        ordinary_budget,
    )
    washington_excluded = _recover_cents(
        person("wa_medicaid_ltss_excluded_income", period)
    )
    texas_excluded = _recover_cents(
        person("tx_medicaid_ltss_excluded_interest_and_dividends", period)
    )
    florida_excluded = _recover_cents(
        person("fl_medicaid_ltss_excluded_income", period)
    )
    colorado_excluded = _recover_cents(
        person("co_medicaid_ltss_excluded_income", period)
    )
    oregon_excluded = _recover_cents(person("or_medicaid_ltss_excluded_income", period))
    states = state.possible_values
    va_aa_raw = _recover_cents(
        max_(
            _month_scoped_batch3(
                "medicaid_ltss_va_aid_and_attendance_income",
                person("medicaid_ltss_va_aid_and_attendance_income", period),
            ),
            0,
        )
    )
    va_aa_state = (
        (state == states.OH)
        | (state == states.OR)
        | (state == states.AL)
        | (state == states.GA)
        | (state == states.IN)
        | (state == states.ID)
    )
    va_aa_excluded = where(
        va_aa_state,
        np.minimum(
            va_aa_raw,
            np.maximum(unearned - oregon_excluded, 0.0),
        ),
        0.0,
    )
    in_ssi_raw = _recover_cents(
        max_(
            _month_scoped_batch3(
                "medicaid_ltss_ssi_income",
                person("medicaid_ltss_ssi_income", period),
            ),
            0,
        )
    )
    in_ssi_excluded = where(
        state == states.IN,
        np.minimum(in_ssi_raw, np.maximum(unearned - va_aa_excluded, 0.0)),
        0.0,
    )
    federal_non_income_raw = _recover_cents(
        max_(person("medicaid_ltss_excluded_non_income", period), 0)
    )
    federal_non_income_state = (
        (state == states.GA) | (state == states.IN) | (state == states.ID)
    )
    federal_non_income_excluded = where(
        federal_non_income_state,
        np.minimum(
            federal_non_income_raw,
            np.maximum(unearned - va_aa_excluded - in_ssi_excluded, 0.0),
        ),
        0.0,
    )
    in_ltci_raw = _recover_cents(
        max_(
            _month_scoped_batch3(
                "medicaid_ltss_long_term_care_insurance_income",
                person("medicaid_ltss_long_term_care_insurance_income", period),
            ),
            0,
        )
    )
    in_ltci_excluded = where(
        state == states.IN,
        np.minimum(
            in_ltci_raw,
            np.maximum(
                unearned
                - va_aa_excluded
                - in_ssi_excluded
                - federal_non_income_excluded,
                0.0,
            ),
        ),
        0.0,
    )
    # Perform the subtraction in float64 on ULP-recovered cent inputs so
    # large gross + exclusion pairs preserve exact cent values while
    # leaving sub-cent synthetic floats untouched and allowing state
    # exclusions (such as Florida's) to offset earned or unearned income.
    non_de_budget = np.maximum(
        gross
        - washington_excluded
        - texas_excluded
        - florida_excluded
        - colorado_excluded
        - oregon_excluded
        - va_aa_excluded
        - in_ssi_excluded
        - federal_non_income_excluded
        - in_ltci_excluded,
        0.0,
    )
    # IDAPA 16.03.05.763-.766 & .872.02: Idaho permits a married
    # institutional applicant budgeted as an individual (with either a
    # community spouse or a spouse institutionalized elsewhere) who is
    # not income-eligible under federal name-on-the-check attribution
    # to elect the community-property (CP) method for initial income
    # eligibility when spouse community income is explicitly supplied
    # (>= 0; default -1 fails closed to name-on-check). Only pre-QIT
    # community income is halved; each spouse retains legally separate
    # income, and valid Miller Trust deposits (IDAPA § 872.02(b)) are
    # deducted from the applicant's allocated CP share rather than halved.
    id_has_cs = person("medicaid_ltss_has_community_spouse", period)
    id_two_spouse_unit = person.marital_unit.nb_persons() == 2
    id_married = (state == states.ID) & (id_has_cs | id_two_spouse_unit)
    p_id = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial.id
    ssi_fbr = parameters(period).gov.ssa.ssi.amount.individual
    id_sil_default = round(float(ssi_fbr * p_id.special_income_limit.rate), 2)
    id_sil_direct = _has_direct_input("medicaid_ltss_special_income_limit", period)
    # Check whether medicaid_ltss_special_income_limit has an actual formula or
    # structural reform (not merely default_value/defined_for metadata) so
    # composing metadata-only reforms on both income and SIL never triggers a
    # CycleError in mixed ID+DE simulations.
    id_sil_structural_reform = False
    id_sil_defined_for = None
    id_sil_default_meta = 0.0
    if getattr(person, "simulation", None) is not None:
        from policyengine_us.system import system as _baseline_system

        _sv = tbs_vars.get("medicaid_ltss_special_income_limit")
        _sb = _baseline_system.variables.get("medicaid_ltss_special_income_limit")
        if _sv is None or _sb is None:
            id_sil_structural_reform = True
        else:
            _sv_fn = _sv.get_formula(period)
            _sb_fn = _sb.get_formula(period)
            _sv_ab = False
            try:
                _abs = parameters(period).gov.abolitions
                _sv_ab = "medicaid_ltss_special_income_limit" in _abs and bool(
                    _abs["medicaid_ltss_special_income_limit"]
                )
            except Exception:
                pass
            _sv_end = getattr(_sv, "end", None)
            _sb_end = getattr(_sb, "end", None)
            _sv_end_changed = _sv_end != _sb_end and (
                _sv_end is not None and str(_sv_end) < str(period.start)
            ) != (_sb_end is not None and str(_sb_end) < str(period.start))
            id_sil_defined_for = getattr(_sv, "defined_for", None)
            id_sil_default_meta = float(getattr(_sv, "default_value", 0) or 0)
            id_sil_structural_reform = (
                getattr(_sv, "is_neutralized", False)
                or getattr(_sv, "is_deleted", False)
                or _sv_ab
                or _sv_end_changed
                or getattr(_sv, "adds", None) is not None
                or getattr(_sv, "subtracts", None) is not None
                or (
                    _sv_fn is not _sb_fn
                    and (
                        _sv_fn is None
                        or _sb_fn is None
                        or getattr(_sv_fn, "__code__", None)
                        != getattr(_sb_fn, "__code__", None)
                    )
                )
            )
    id_sil_overridden = id_sil_direct or id_sil_structural_reform
    if (
        (not id_sil_overridden)
        and id_sil_defined_for is not None
        and np.any(state == states.ID)
    ):
        _df_var = tbs_vars.get(id_sil_defined_for)
        _df_entity_key = getattr(getattr(_df_var, "entity", None), "key", "person")
        _df_period = (
            period.this_year
            if getattr(_df_var, "definition_period", None) == YEAR
            else period
        )
        if _df_entity_key == "person":
            _df_raw = person(id_sil_defined_for, _df_period)
        else:
            _df_raw = getattr(person, _df_entity_key)(id_sil_defined_for, _df_period)
        _df_mask = np.asarray(_df_raw, dtype=bool)
        id_sil_effective_default = np.where(
            _df_mask, id_sil_default, max(id_sil_default_meta, 0.0)
        )
    else:
        id_sil_effective_default = id_sil_default
    if np.any(state == states.ID) and (
        not np.any(state == states.DE) or id_sil_overridden
    ):
        id_sil_var = _recover_cents(
            person("medicaid_ltss_special_income_limit", period)
        )
        id_sil = (
            np.maximum(id_sil_var, 0.0)
            if id_sil_overridden
            else where(id_sil_var > 0.0, id_sil_var, id_sil_effective_default)
        )
    else:
        id_sil = id_sil_effective_default
        if np.any(state == states.ID):
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store(
                    "medicaid_ltss_special_income_limit",
                    period,
                    next_sequence_number(),
                )
    id_cs_income_raw = _recover_cents(
        person("medicaid_ltss_community_spouse_countable_income", period)
    )
    id_has_cs_income = id_cs_income_raw >= 0.0
    id_cs_income = np.maximum(id_cs_income_raw, 0.0)
    pre_qit_gross = gross_earned_f64 + gross_unearned_f64
    id_qit_excluded = np.maximum(pre_qit_gross - gross, 0.0)
    id_pre_qit_countable = np.maximum(
        pre_qit_gross - va_aa_excluded - federal_non_income_excluded, 0.0
    )
    id_separate = np.minimum(
        _recover_cents(
            max_(person("medicaid_ltss_applicant_separate_income", period), 0)
        ),
        id_pre_qit_countable,
    )
    id_community_applicant = np.maximum(id_pre_qit_countable - id_separate, 0.0)
    id_cp_share = (id_community_applicant + id_cs_income) / 2.0 + id_separate
    id_cp_budget = np.maximum(id_cp_share - id_qit_excluded, 0.0)
    # IDAPA 16.03.05.761: when both spouses in a two-spouse marital unit
    # are institutionalized (neither has a community spouse) and one
    # institutional spouse elects the CP method because it lowers an
    # over-cap name-on-check budget, both institutional spouses must use
    # the shared CP method rather than mixing CP and name-on-check. If
    # the second spouse omitted the reciprocal spouse-income input (-1),
    # infer their spouse's community income from the marital unit.
    setting = person("medicaid_ltss_setting", period)
    waiver = person("medicaid_ltss_waiver", period)
    if np.any(state == states.ID) and (
        not np.any(state == states.DE)
        or _has_direct_input("medicaid_ltss_assistance_unit_size", period)
        or not _is_unmodified_baseline("medicaid_ltss_assistance_unit_size", period)
    ):
        id_au_size = person("medicaid_ltss_assistance_unit_size", period)
    else:
        id_au_size = person("medicaid_ltss_non_delaware_assistance_unit_size", period)
        if np.any(state == states.ID):
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store(
                    "medicaid_ltss_assistance_unit_size",
                    period,
                    next_sequence_number(),
                )
    id_institutional = (
        (setting == setting.possible_values.INSTITUTIONAL)
        & (waiver == waiver.possible_values.NONE)
        & person("is_ssi_aged_blind_disabled", period.this_year)
        & ~_month_scoped_batch3(
            "medicaid_ltss_is_hospital_inpatient",
            person("medicaid_ltss_is_hospital_inpatient", period),
        )
        & (id_au_size == 1)
    )
    # IDAPA 16.03.05.762: for a non-FSI married couple (no community
    # spouse), the SSI method is mandatory whenever either spouse
    # receives SSI, receives AABD cash, or has a filed and approved SSI
    # or AABD application, precluding CP budgeting.
    id_aabd_holder = (
        person.get_holder("id_aabd")
        if getattr(person, "simulation", None) is not None
        else None
    )
    id_aabd_input_periods = (
        id_aabd_holder.get_input_periods(branch_name=branch_name)
        if id_aabd_holder is not None
        else ()
    )
    id_aabd_has_input = (
        period in id_aabd_input_periods or period.this_year in id_aabd_input_periods
    )
    # Always evaluate id_aabd and receives_ssi for Idaho simulations so
    # PolicyEngine's dependency tracker invalidates cached results if a
    # named branch sets an explicit input after initial calculation.
    if np.any(state == states.ID):
        try:
            id_aabd_value = person("id_aabd", period)
        except AttributeError:
            id_aabd_value = np.zeros_like(non_de_budget)
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store("id_aabd", period, next_sequence_number())
    else:
        id_aabd_value = np.zeros_like(non_de_budget)
    id_aabd_explicit = (id_aabd_value > 0) if id_aabd_has_input else False
    receives_ssi_holder = (
        person.get_holder("receives_ssi")
        if getattr(person, "simulation", None) is not None
        else None
    )
    receives_ssi_input_periods = (
        receives_ssi_holder.get_input_periods(branch_name=branch_name)
        if receives_ssi_holder is not None
        else ()
    )
    receives_ssi_has_period_input = (
        period in receives_ssi_input_periods
        or period.this_year in receives_ssi_input_periods
    )
    if np.any(state == states.ID):
        try:
            id_receives_ssi_value = person("receives_ssi", period)
        except AttributeError:
            id_receives_ssi_value = np.zeros_like(non_de_budget, dtype=bool)
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store("receives_ssi", period, next_sequence_number())
    else:
        id_receives_ssi_value = np.zeros_like(non_de_budget, dtype=bool)
    id_receives_ssi = (
        id_receives_ssi_value
        if (
            receives_ssi_has_period_input
            or not _is_unmodified_baseline("receives_ssi", period)
        )
        else False
    )
    id_non_fsi_ssi_mandatory = (
        ~id_has_cs
        & id_two_spouse_unit
        & person.marital_unit.any(
            (
                _month_scoped_batch3(
                    "medicaid_ltss_ssi_income",
                    person("medicaid_ltss_ssi_income", period),
                )
                > 0
            )
            | id_receives_ssi
            | id_aabd_explicit
            | person(
                "id_medicaid_ltss_receives_aabd_cash_or_approved_ssi_aabd",
                period,
            )
        )
    )
    id_over_sil = np.round(non_de_budget, 6) > id_sil
    id_cp_helps = np.round(id_cp_budget, 6) < np.round(non_de_budget, 6)
    id_explicit_cp = person.marital_unit(
        "id_medicaid_ltss_elects_community_property_method", period
    )
    id_inferred_spouse_community = np.maximum(
        person.marital_unit.sum(id_community_applicant) - id_community_applicant,
        0.0,
    )
    id_effective_cs_income = where(
        id_has_cs_income, id_cs_income, id_inferred_spouse_community
    )
    id_shared_cp_budget = np.maximum(
        (id_community_applicant + id_effective_cs_income) / 2.0
        + id_separate
        - id_qit_excluded,
        0.0,
    )
    # IDAPA 16.03.05.761-.767: for a non-FSI two-spouse couple without an
    # explicit election, only auto-apply the shared CP method when it makes
    # strictly more institutionalized spouses BOTH income- and resource-
    # eligible than the SSI method, and apply the chosen method uniformly to
    # both income and resources (never mixing CP income with SSI resources).
    if np.any(state == states.ID) and (
        not np.any(state == states.DE)
        or _has_direct_input("medicaid_ltss_countable_resources", period)
        or not _is_unmodified_baseline("medicaid_ltss_countable_resources", period)
    ):
        id_resources64 = _recover_cents(
            person("medicaid_ltss_countable_resources", period)
        )
    else:
        id_resources64 = _recover_cents(
            person("medicaid_ltss_individual_countable_resources", period)
        )
        if np.any(state == states.ID):
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store(
                    "medicaid_ltss_countable_resources",
                    period,
                    next_sequence_number(),
                )
    id_res_cents = np.asarray(
        person("medicaid_ltss_countable_resources_cents", period), dtype=np.int64
    )
    id_resources64 = where(id_res_cents >= 0, id_res_cents / 100.0, id_resources64)
    id_res_limit64 = _recover_cents(
        parameters(period).gov.ssa.ssi.eligibility.resources.limit.individual
    )
    # IDAPA 16.03.05.764: split only marital community resources 50/50
    # while each spouse retains 100% of legally separate resources.
    id_sep_res64 = np.minimum(
        _recover_cents(
            max_(person("medicaid_ltss_applicant_separate_resources", period), 0)
        ),
        id_resources64,
    )
    id_comm_res64 = np.maximum(id_resources64 - id_sep_res64, 0.0)
    id_cp_resources64 = person.marital_unit.sum(id_comm_res64) / 2.0 + id_sep_res64
    id_fsi_eligible_count = person.marital_unit.sum(
        id_institutional
        & (np.round(non_de_budget, 6) <= id_sil)
        & (np.round(id_resources64, 6) <= np.round(id_res_limit64, 6))
    )
    id_cp_eligible_count = person.marital_unit.sum(
        id_institutional
        & (np.round(id_shared_cp_budget, 6) <= id_sil)
        & (np.round(id_cp_resources64, 6) <= np.round(id_res_limit64, 6))
    )
    id_over_res = np.round(id_resources64, 6) > np.round(id_res_limit64, 6)
    id_cp_res_helps = np.round(id_cp_resources64, 6) < np.round(id_resources64, 6)
    id_both_inst = person.marital_unit.sum(id_institutional) == 2
    id_cp_elects = (
        (state == states.ID)
        & id_institutional
        & ~id_non_fsi_ssi_mandatory
        & (
            (id_has_cs_income & id_over_sil & id_cp_helps)
            | ((id_has_cs_income | id_both_inst) & id_over_res & id_cp_res_helps)
        )
    )
    id_auto_shared_cp = person.marital_unit.any(id_cp_elects) & (
        id_cp_eligible_count > id_fsi_eligible_count
    )
    id_shared_cp_unit = (
        (state == states.ID)
        & id_institutional
        & ~id_has_cs
        & ~id_non_fsi_ssi_mandatory
        & id_two_spouse_unit
        & (id_auto_shared_cp | id_explicit_cp)
    )
    non_de_budget = where(
        id_shared_cp_unit,
        id_shared_cp_budget,
        where(
            id_married
            & ~id_has_cs
            & ~id_non_fsi_ssi_mandatory
            & id_has_cs_income
            & id_explicit_cp,
            id_cp_budget,
            where(
                (state == states.ID)
                & id_has_cs
                & ~id_non_fsi_ssi_mandatory
                & id_has_cs_income
                & id_over_sil,
                np.minimum(non_de_budget, id_cp_budget),
                non_de_budget,
            ),
        ),
    )
    return (
        where(
            state == states.DE,
            delaware_budget,
            non_de_budget,
        ),
        id_shared_cp_unit,
    )
