from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial._entered_ssi_unearned_income import (
    annualized_ltss_unearned_source,
    sources_added_to_entered_ssi_unearned_income,
)
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)
from policyengine_us.tools.ltss_mn_inputs import ltss_is_hospital_inpatient_at


class medicaid_ltss_couple_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS countable income under a couple budget"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Computes the spouses' combined income budget independently of "
        "the assistance-unit election, returning the same combined amount "
        "for each spouse. Delaware applies one $20 general exclusion to "
        "the couple's non-needs-based unearned income first, then carries "
        "the unused exclusion to combined earnings before deducting $65 "
        "and the spouses' qualifying impairment-related work expenses, "
        "then counting half the earnings remainder (DSSM 20200.2(f), "
        "20240.1 and 20240.3; 20 CFR 416.1112(c)(4)-(7)). Each person's "
        "expenses are limited to their own earnings before aggregation. "
        "Other modeled states use combined income after their qualified "
        "income trust treatment. Texas also excludes qualifying "
        "interest and dividends under MEPD E-3331.1 and E-3331.2."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/e-3300-sources-unearned-income",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=9",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=10",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=67",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=5",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
    )

    def formula_2026_01_01(person, period, parameters):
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

            var_obj = tbs_vars.get(var_name)
            base_obj = _baseline_system.variables.get(var_name)
            if var_obj is None or base_obj is None:
                return False
            if getattr(var_obj, "is_neutralized", False) or getattr(
                var_obj, "is_deleted", False
            ):
                return False
            if var_obj.definition_period != target_period.unit:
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
            if getattr(var_obj, "subtracts", None) != getattr(
                base_obj, "subtracts", None
            ):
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

        own_earned = _recover_cents(
            person("medicaid_ltss_qit_adjusted_earned_income", period)
        )
        own_unearned = _recover_cents(
            person("medicaid_ltss_qit_adjusted_unearned_income", period)
        )
        direct_earned_override = (
            _has_direct_input("medicaid_ltss_gross_earned_income", period)
            or _has_direct_input("medicaid_ltss_qit_adjusted_earned_income", period)
            or not _is_unmodified_baseline("medicaid_ltss_gross_earned_income", period)
            or not _is_unmodified_baseline(
                "medicaid_ltss_qit_adjusted_earned_income", period
            )
        )
        direct_unearned_override = (
            _has_direct_input("medicaid_ltss_gross_unearned_income", period)
            or _has_direct_input("medicaid_ltss_qit_adjusted_unearned_income", period)
            or not _is_unmodified_baseline(
                "medicaid_ltss_gross_unearned_income", period
            )
            or not _is_unmodified_baseline(
                "medicaid_ltss_qit_adjusted_unearned_income", period
            )
        )

        def _b4_rep_scoped(var_name, raw_values):
            sim_c = getattr(person, "simulation", None)
            h_c = person.get_holder(var_name) if sim_c is not None else None
            if sim_c is not None:
                v_obj = sim_c.tax_benefit_system.variables.get(var_name)
                if v_obj is not None and (
                    (
                        v_obj.get_formula(period) is not None
                        and not _ltss_formula_returned_none(sim_c, h_c, period)
                    )
                    or (
                        v_obj.get_formula(period) is None
                        and (
                            getattr(v_obj, "adds", None) is not None
                            or getattr(v_obj, "subtracts", None) is not None
                        )
                    )
                ):
                    return raw_values
            in_ps = (
                h_c.get_input_periods(branch_name=branch_name)
                if h_c is not None
                else ()
            )
            if period in in_ps or period.this_year in in_ps:
                return raw_values
            b4_c = (state == states.AZ) | (state == states.TN) | (state == states.NM)
            return where(
                b4_c, np.full_like(raw_values, -1.0, dtype=np.float64), raw_values
            )

        batch3_state_c = (
            (state == states.GA)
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
            | (state == states.IA)
            | (state == states.NV)
            | (state == states.SC)
            | (state == states.WY)
            | (state == states.VA)
            | (state == states.PA)
            | (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
        )

        def _month_scoped_batch3(var_name, raw_values):
            sim_c = getattr(person, "simulation", None)
            h_c = person.get_holder(var_name) if sim_c is not None else None
            if sim_c is not None:
                v_obj = sim_c.tax_benefit_system.variables.get(var_name)
                if v_obj is not None and (
                    (
                        v_obj.get_formula(period) is not None
                        and not _ltss_formula_returned_none(sim_c, h_c, period)
                    )
                    or (
                        v_obj.get_formula(period) is None
                        and (
                            getattr(v_obj, "adds", None) is not None
                            or getattr(v_obj, "subtracts", None) is not None
                        )
                    )
                ):
                    return raw_values
            in_ps = (
                h_c.get_input_periods(branch_name=branch_name)
                if h_c is not None
                else ()
            )
            if period in in_ps or period.this_year in in_ps:
                return raw_values
            return where(batch3_state_c, np.zeros_like(raw_values), raw_values)

        used_annual_earned = (
            (state != states.DE)
            & (
                _b4_rep_scoped(
                    "medicaid_ltss_reported_gross_earned_income",
                    person("medicaid_ltss_reported_gross_earned_income", period),
                )
                == -1
            )
            & (person("medicaid_ltss_gross_earned_income_override", period) < 0)
            & (not direct_earned_override)
        )
        used_annual_unearned = (
            (state != states.DE)
            & (
                _b4_rep_scoped(
                    "medicaid_ltss_reported_gross_unearned_income",
                    person("medicaid_ltss_reported_gross_unearned_income", period),
                )
                == -1
            )
            & (person("medicaid_ltss_gross_unearned_income_override", period) < 0)
            & (not direct_unearned_override)
        )
        if np.any(used_annual_earned):
            earned_sources = parameters(year).gov.ssa.ssi.income.sources.earned
            all_e_vars = all(source in tbs_vars for source in earned_sources)
            raw_e_sum = np.zeros_like(own_earned, dtype=np.float64)
            for source in earned_sources:
                val = (
                    _exact_annual_64(source)
                    if source in tbs_vars
                    else np.full_like(
                        own_earned,
                        float(
                            person.simulation.tax_benefit_system.parameters.get_child(
                                source
                            )(year)
                        ),
                        dtype=np.float64,
                    )
                )
                raw_e_sum = raw_e_sum + val
            if "employment_income" in earned_sources:
                wages = np.maximum(_exact_annual_64("employment_income"), 0.0)
                fica_pretax_sources = parameters(
                    year
                ).gov.irs.gross_income.fica_pre_tax_contributions
                fica_pretax_sum = np.zeros_like(own_earned, dtype=np.float64)
                for pt_src in fica_pretax_sources:
                    if pt_src in tbs_vars:
                        fica_pretax_sum = fica_pretax_sum + _exact_annual_64(pt_src)
                pretax = np.maximum(fica_pretax_sum, 0.0)
                raw_e_sum = raw_e_sum - np.minimum(wages, pretax)
            n_people = len(own_earned)

            def _ssi_direct_override_mask(var_name, target_period):
                if not _is_unmodified_baseline(var_name, target_period):
                    return np.ones(n_people, dtype=bool)
                sim = getattr(person, "simulation", None)
                if sim is None:
                    return np.zeros(n_people, dtype=bool)
                holder = person.get_holder(var_name)
                if holder is None or target_period not in holder.get_input_periods(
                    branch_name=branch_name
                ):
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
                        and holder._get_array_from_storage(target_period, anc_b)
                        is not None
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
                                    if (
                                        isinstance(ax, dict)
                                        and ax.get("name") == var_name
                                    ):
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
                                                and ax_p.start.year
                                                == target_period.start.year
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

            ssi_e_override_mask = _ssi_direct_override_mask("ssi_earned_income", year)
            if all_e_vars or np.any(ssi_e_override_mask):
                try:
                    ssi_e_val = _recover_cents(person("ssi_earned_income", year))
                except AttributeError:
                    ssi_e_val = raw_e_sum
                    _sh = getattr(person.simulation, "_store_history", None)
                    if _sh is not None:
                        from policyengine_core.data_storage.store_history import (
                            next_sequence_number,
                        )

                        _sh.record_store(
                            "ssi_earned_income", year, next_sequence_number()
                        )
            else:
                ssi_e_val = raw_e_sum
                _sh = getattr(person.simulation, "_store_history", None)
                if _sh is not None:
                    from policyengine_core.data_storage.store_history import (
                        next_sequence_number,
                    )

                    _sh.record_store("ssi_earned_income", year, next_sequence_number())
            g_e = np.maximum(
                where(ssi_e_override_mask, ssi_e_val, raw_e_sum)
                / float(MONTHS_IN_YEAR),
                0.0,
            )
            e_dep = np.minimum(
                np.maximum(
                    _recover_cents(
                        max_(
                            _month_scoped_batch3(
                                "medicaid_ltss_earned_income_deposited_to_qit",
                                person(
                                    "medicaid_ltss_earned_income_deposited_to_qit",
                                    period,
                                ),
                            ),
                            0,
                        )
                    )
                    - _recover_cents(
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
                g_e,
            )
            e_cov = np.minimum(
                _recover_cents(
                    max_(person("medicaid_ltss_qit_covered_earned_income", period), 0)
                ),
                g_e,
            )
            e_cov_dep = np.minimum(
                _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_qit_covered_earned_income_deposited", period
                        ),
                        0,
                    )
                ),
                np.minimum(e_cov, e_dep),
            )
            e_add = where(
                person("tx_medicaid_ltss_qit_opening_month_exclusion_applies", period),
                e_cov - e_cov_dep,
                0.0,
            )
            is_temp_hosp_from_ltss_facility = person(
                "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
                period,
            ) | person(
                "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
                period,
            )
            e_no_qit = (
                person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
                | person("or_medicaid_ltss_income_trust_invalid", period)
                | (
                    (
                        (state == states.TN)
                        & (
                            _month_scoped_batch3(
                                "medicaid_ltss_is_hospital_inpatient",
                                person("medicaid_ltss_is_hospital_inpatient", period),
                            )
                            > 0
                        )
                        & (~is_temp_hosp_from_ltss_facility)
                    )
                    | (
                        (state == states.MS)
                        & person(
                            "ms_medicaid_ltss_is_acute_care_only_hospital_stay",
                            period,
                        )
                        & person("medicaid_ltss_is_hospital_inpatient", period)
                    )
                )
                | (state == states.WA)
                | (state == states.CO)
            )
            own_earned = where(
                used_annual_earned,
                where(e_no_qit, g_e, np.maximum(g_e - e_dep - e_add, 0.0)),
                own_earned,
            )
        if np.any(used_annual_unearned):
            raw_u_sum = np.zeros_like(own_unearned, dtype=np.float64)
            n_people_u = len(own_unearned)
            if not _is_unmodified_baseline("ssi_unearned_income", year):
                ssi_u_override_mask = np.ones(n_people_u, dtype=bool)
            else:
                sim_u = getattr(person, "simulation", None)
                h_u = (
                    person.get_holder("ssi_unearned_income")
                    if sim_u is not None
                    else None
                )
                if h_u is None or year not in h_u.get_input_periods(
                    branch_name=branch_name
                ):
                    ssi_u_override_mask = np.zeros(n_people_u, dtype=bool)
                else:
                    arr_u = h_u.get_array(year, branch_name=branch_name)
                    arr_u_np = (
                        np.asarray(arr_u, dtype=np.float64)
                        if arr_u is not None
                        else np.zeros(n_people_u, dtype=np.float64)
                    )
                    cur_u = sim_u
                    anc_u = []
                    while cur_u is not None:
                        b_u = getattr(cur_u, "branch_name", "default")
                        if b_u not in anc_u:
                            anc_u.append(b_u)
                        cur_u = getattr(cur_u, "parent_branch", None)
                    full_u = any(
                        b_u != "default"
                        and h_u._get_array_from_storage(year, b_u) is not None
                        for b_u in anc_u
                    )
                    rec_u = getattr(h_u, "_ltss_set_inputs", None)
                    if not full_u and rec_u:
                        full_u = any((b_u, year) in rec_u for b_u in anc_u)
                    if full_u:
                        ssi_u_override_mask = np.ones(n_people_u, dtype=bool)
                    else:
                        sit_u = (
                            sim_u.situation_input.get("people", {})
                            if isinstance(getattr(sim_u, "situation_input", None), dict)
                            else {}
                        )
                        pids_u = list(getattr(person, "ids", ()))
                        if len(pids_u) == n_people_u and sit_u:
                            from policyengine_core import periods as pe_periods

                            raw_def_u = getattr(sim_u, "default_input_period", None)
                            def_p_u = None
                            if raw_def_u is not None:
                                try:
                                    def_p_u = pe_periods.period(str(raw_def_u))
                                except Exception:
                                    def_p_u = None
                            bkeys_u = list(sit_u.keys())
                            nb_u = len(bkeys_u)
                            ax_u = (
                                nb_u > 0
                                and n_people_u >= nb_u
                                and n_people_u % nb_u == 0
                                and all(
                                    pids_u[i] == f"{bkeys_u[i % nb_u]}{i // nb_u}"
                                    for i in range(n_people_u)
                                )
                            )
                            mask_u = np.zeros(n_people_u, dtype=bool)
                            any_su = False
                            for idx, pid in enumerate(pids_u):
                                orig = bkeys_u[idx % nb_u] if ax_u else pid
                                pd_u = sit_u.get(orig)
                                if (
                                    not isinstance(pd_u, dict)
                                    or "ssi_unearned_income" not in pd_u
                                ):
                                    continue
                                vin_u = pd_u.get("ssi_unearned_income")
                                if vin_u is None:
                                    continue
                                if isinstance(vin_u, dict):
                                    for k, val in vin_u.items():
                                        if val is None:
                                            continue
                                        try:
                                            pk = pe_periods.period(str(k))
                                        except Exception:
                                            continue
                                        if pk == year or (
                                            pk.unit == YEAR
                                            and pk.start.year == year.start.year
                                        ):
                                            mask_u[idx] = True
                                            any_su = True
                                            break
                                elif def_p_u is not None and (
                                    def_p_u == year
                                    or (
                                        def_p_u.unit == YEAR
                                        and def_p_u.start.year == year.start.year
                                    )
                                ):
                                    mask_u[idx] = True
                                    any_su = True
                            if ax_u:
                                axes_u = sim_u.situation_input.get("axes")
                                if isinstance(axes_u, (list, tuple)):
                                    for grp in axes_u:
                                        if not isinstance(grp, (list, tuple)):
                                            continue
                                        for ax in grp:
                                            if (
                                                isinstance(ax, dict)
                                                and ax.get("name")
                                                == "ssi_unearned_income"
                                            ):
                                                try:
                                                    ap = pe_periods.period(
                                                        str(
                                                            ax.get("period")
                                                            or raw_def_u
                                                        )
                                                    )
                                                except Exception:
                                                    ap = None
                                                if ap is not None and (
                                                    ap == year
                                                    or (
                                                        ap.unit == YEAR
                                                        and ap.start.year
                                                        == year.start.year
                                                    )
                                                ):
                                                    ai = int(ax.get("index", 0))
                                                    if 0 <= ai < nb_u:
                                                        mask_u[ai::nb_u] = True
                                                        any_su = True
                            if any_su:
                                om_u = ~mask_u
                                if np.any(om_u) and np.any(
                                    arr_u_np[om_u] != h_u.variable.default_value
                                ):
                                    ssi_u_override_mask = np.ones(
                                        n_people_u, dtype=bool
                                    )
                                else:
                                    ssi_u_override_mask = mask_u
                            else:
                                ssi_u_override_mask = np.ones(n_people_u, dtype=bool)
                        else:
                            arr_u_f32 = (
                                np.asarray(arr_u, dtype=np.float32)
                                if arr_u is not None
                                else np.zeros(n_people_u, dtype=np.float32)
                            )
                            ssi_u_override_mask = (arr_u_f32 != 0.0) | (
                                ~np.signbit(arr_u_f32)
                            )
                if np.any(used_annual_unearned & (~ssi_u_override_mask)):
                    unearned_sources = ssi_gross_unearned_sources(parameters, year)
                    for source in unearned_sources:
                        val = (
                            _exact_annual_64(source)
                            if source in tbs_vars
                            else np.full_like(
                                own_unearned,
                                float(
                                    person.simulation.tax_benefit_system.parameters.get_child(
                                        source
                                    )(year)
                                ),
                                dtype=np.float64,
                            )
                        )
                        raw_u_sum = raw_u_sum + np.maximum(val, 0.0)
            ssi_u_val = _recover_cents(person("ssi_unearned_income", year))
            # An entered ssi_unearned_income leaves out the sources SSI
            # excludes, so they are added to it as they are summed by source.
            ssi_u_added_sources = sources_added_to_entered_ssi_unearned_income(
                person, year, parameters
            )
            if ssi_u_added_sources and np.any(
                used_annual_unearned & ssi_u_override_mask
            ):
                ssi_u_val = np.maximum(ssi_u_val, 0.0)
                for source in ssi_u_added_sources:
                    added = annualized_ltss_unearned_source(
                        person, period, source, _exact_annual_64(source), _recover_cents
                    )
                    ssi_u_val = ssi_u_val + added
            g_u = np.maximum(
                where(ssi_u_override_mask, ssi_u_val, raw_u_sum)
                / float(MONTHS_IN_YEAR),
                0.0,
            )
            u_dep = np.minimum(
                np.maximum(
                    _recover_cents(
                        max_(
                            _month_scoped_batch3(
                                "medicaid_ltss_unearned_income_deposited_to_qit",
                                person(
                                    "medicaid_ltss_unearned_income_deposited_to_qit",
                                    period,
                                ),
                            ),
                            0,
                        )
                    )
                    - _recover_cents(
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
                g_u,
            )
            u_cov = np.minimum(
                _recover_cents(
                    max_(person("medicaid_ltss_qit_covered_unearned_income", period), 0)
                ),
                g_u,
            )
            u_cov_dep = np.minimum(
                _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_qit_covered_unearned_income_deposited",
                            period,
                        ),
                        0,
                    )
                ),
                np.minimum(u_cov, u_dep),
            )
            u_add = where(
                person("tx_medicaid_ltss_qit_opening_month_exclusion_applies", period),
                u_cov - u_cov_dep,
                0.0,
            )
            is_temp_hosp_from_ltss_u = person(
                "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
                period,
            ) | person(
                "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
                period,
            )
            u_no_qit = (
                person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
                | person("co_medicaid_ltss_income_trust_invalid", period)
                | person("or_medicaid_ltss_income_trust_invalid", period)
                | (
                    (
                        (state == states.TN)
                        & (
                            _month_scoped_batch3(
                                "medicaid_ltss_is_hospital_inpatient",
                                ltss_is_hospital_inpatient_at(
                                    person, period, parameters
                                ),
                            )
                            > 0
                        )
                        & (~is_temp_hosp_from_ltss_u)
                    )
                    | (
                        (state == states.MS)
                        & person(
                            "ms_medicaid_ltss_is_acute_care_only_hospital_stay",
                            period,
                        )
                        & ltss_is_hospital_inpatient_at(person, period, parameters)
                    )
                )
                | (state == states.WA)
            )
            own_unearned = where(
                used_annual_unearned,
                where(u_no_qit, g_u, np.maximum(g_u - u_dep - u_add, 0.0)),
                own_unearned,
            )
        earned = person.marital_unit.sum(own_earned)
        unearned = person.marital_unit.sum(own_unearned)
        needs_based = person.marital_unit.sum(
            _recover_cents(
                person("medicaid_ltss_qit_adjusted_needs_based_income", period)
            )
        )
        unearned_disregard = np.minimum(
            np.maximum(unearned - needs_based, 0.0), float(ssi_exclusions.general)
        )
        unused_general_disregard = np.maximum(
            float(ssi_exclusions.general) - unearned_disregard, 0.0
        )
        impairment_expenses = person.marital_unit.sum(
            _recover_cents(
                person(
                    "medicaid_ltss_excluded_impairment_related_work_expenses", period
                )
            )
        )
        countable_earned = np.maximum(
            earned
            - unused_general_disregard
            - float(ssi_exclusions.earned)
            - impairment_expenses,
            0.0,
        ) * (1.0 - float(ssi_exclusions.earned_share))
        delaware_budget = unearned - unearned_disregard + countable_earned
        texas_excluded = person.marital_unit.sum(
            _recover_cents(
                person("tx_medicaid_ltss_excluded_interest_and_dividends", period)
            )
        )
        return where(
            state == state.possible_values.DE,
            delaware_budget,
            np.maximum(earned + unearned - texas_excluded, 0.0),
        )
