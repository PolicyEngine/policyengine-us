from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)


class medicaid_ltss_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS gross monthly earned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own monthly work income before Medicaid LTSS income "
        "exclusions or qualified income trust deposits. Defaults to one "
        "twelfth of the annual SSI earnings sources, before spousal deeming. "
        "States whose screens follow SSI's net earnings rule take the "
        "self-employment deduction from positive business profit; the others "
        "count the amounts before that deduction. A nonnegative "
        "medicaid_ltss_reported_gross_earned_income supplies the actual "
        "month's amount for that person, including work income outside "
        "those sources. Unspecified people retain the annual-source "
        "default independently of other people's monthly reports. Each "
        "spouse reports their own income; the model combines it when "
        "couple budgeting applies."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"

    def formula(person, period, parameters):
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

        direct_override = _recover_cents(
            person("medicaid_ltss_gross_earned_income_override", period)
        )
        has_direct_override = direct_override >= 0
        reported = _recover_cents(
            person("medicaid_ltss_reported_gross_earned_income", period)
        )
        state = person.household("state_code", period)
        states = state.possible_values
        batch4_state = (
            (state == states.AZ) | (state == states.TN) | (state == states.NM)
        )
        sim_e = getattr(person, "simulation", None)
        bn_e = (
            getattr(sim_e, "branch_name", "default") if sim_e is not None else "default"
        )
        rep_e_v = (
            sim_e.tax_benefit_system.variables.get(
                "medicaid_ltss_reported_gross_earned_income"
            )
            if sim_e is not None
            else None
        )
        rep_e_h = (
            person.get_holder("medicaid_ltss_reported_gross_earned_income")
            if sim_e is not None
            else None
        )
        rep_e_reformed = rep_e_v is not None and (
            (
                rep_e_v.get_formula(period) is not None
                and not _ltss_formula_returned_none(sim_e, rep_e_h, period)
            )
            or (
                rep_e_v.get_formula(period) is None
                and (
                    bool(getattr(rep_e_v, "adds", None))
                    or bool(getattr(rep_e_v, "subtracts", None))
                )
            )
        )
        if not rep_e_reformed and sim_e is not None:
            rep_e_in = (
                rep_e_h.get_input_periods(branch_name=bn_e)
                if rep_e_h is not None
                else ()
            )
            if period not in rep_e_in and period.this_year not in rep_e_in:
                reported = where(batch4_state, -1.0, reported)
        use_annual = (~has_direct_override) & (reported == -1)
        if not use_annual.any():
            return np.where(
                has_direct_override,
                np.maximum(direct_override, 0.0),
                np.maximum(reported, 0.0),
            )
        year = period.this_year
        batch3_nese_state = (
            (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
        )
        sources = parameters(year).gov.ssa.ssi.income.sources.earned
        p_se = parameters(year).gov.irs.self_employment
        nese_factor = 1.0 - 0.5 * (
            float(p_se.rate.social_security) + float(p_se.rate.medicare)
        )
        tbs_vars = (
            person.simulation.tax_benefit_system.variables
            if getattr(person, "simulation", None) is not None
            else {}
        )
        all_sources_are_vars = all(source in tbs_vars for source in sources)
        branch_name = getattr(person.simulation, "branch_name", "default")

        def _is_unmodified_leaf_base(var_name):
            if getattr(person, "simulation", None) is None:
                return False
            holder = person.get_holder(var_name)
            if holder is not None and year in holder.get_input_periods(
                branch_name=branch_name
            ):
                return False
            from policyengine_us.system import system as _baseline_system

            v_obj = tbs_vars.get(var_name)
            b_obj = _baseline_system.variables.get(var_name)
            if v_obj is None or b_obj is None:
                return False
            if getattr(v_obj, "is_neutralized", False) or getattr(
                v_obj, "is_deleted", False
            ):
                return False
            if v_obj.definition_period != year.unit:
                return False
            try:
                ab = parameters(year).gov.abolitions
                if var_name in ab and bool(ab[var_name]):
                    return False
            except Exception:
                pass
            return (
                v_obj.get_formula(year) is None
                and getattr(v_obj, "adds", None) == getattr(b_obj, "adds", None)
                and not getattr(v_obj, "subtracts", None)
                and getattr(v_obj, "defined_for", None)
                == getattr(b_obj, "defined_for", None)
            )

        def _exact_annual_64(var_name):
            val = _recover_cents(person(var_name, year))
            if not _is_unmodified_leaf_base(var_name):
                return val
            adds_list = getattr(tbs_vars.get(var_name), "adds", None)
            if adds_list and isinstance(adds_list, (list, tuple)):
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

        # Federal SSI methodology (42 USC 1382a(a)(1)(B), 42 USC 411(a)(11),
        # 42 USC 1396a(r)(2), 20 CFR 416.1111(b); elected by Indiana 405 IAC
        # 2-1.1-5(a) overriding manual PM § 3410.15 and binding on SSI-criteria
        # states GA and ID over more restrictive manual/rule limits — see
        # us-in:medicaid-ltss-self-employment-loss-offset,
        # us-in:medicaid-ltss-positive-self-employment-nese-floor,
        # us-ga:medicaid-ltss-positive-self-employment-nese-floor, and
        # us-id:medicaid-ltss-self-employment-nese-tax-paid-gate): net
        # self-employment losses offset wages, and for Batch 3 states
        # (GA, IN, ID) Schedule C, active Schedule F farm operations
        # (farm_operations_income), and K-1 Box 14 partnership self-employment
        # earnings (partnership_self_employment_net_earnings) are combined and
        # all positive net earnings are multiplied by the statutory 0.9235
        # NESE factor (1 - 0.5 * (SE OASDI rate + SE HI rate) under
        # 42 USC 411(a)(11) / IRC § 1402(a)(12)) without importing § 411(b)'s
        # $400 taxable-income floor or OASDI wage-base gate.
        se_source_names = {
            "self_employment_income",
            "sstb_self_employment_income",
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        }
        raw_component_total = np.zeros_like(reported, dtype=np.float64)
        non_se_total = np.zeros_like(reported, dtype=np.float64)
        se_total = np.zeros_like(reported, dtype=np.float64)
        for source in sources:
            if source in tbs_vars:
                val = _exact_annual_64(source)
            else:
                val = np.full_like(
                    reported,
                    float(
                        person.simulation.tax_benefit_system.parameters.get_child(
                            source
                        )(year)
                    ),
                    dtype=np.float64,
                )
            raw_component_total = raw_component_total + val
            if source in se_source_names:
                se_total = se_total + val
            else:
                non_se_total = non_se_total + val
        for extra_se_source in (
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        ):
            if extra_se_source not in sources and extra_se_source in tbs_vars:
                se_total = se_total + _exact_annual_64(extra_se_source)
        wages_for_fica = np.maximum(_exact_annual_64("employment_income"), 0.0)
        fica_pretax_sources = parameters(
            year
        ).gov.irs.gross_income.fica_pre_tax_contributions
        fica_pretax_sum = np.zeros_like(reported, dtype=np.float64)
        for pt_src in fica_pretax_sources:
            if pt_src in tbs_vars:
                fica_pretax_sum = fica_pretax_sum + _exact_annual_64(pt_src)
        pretax_for_fica = np.maximum(fica_pretax_sum, 0.0)
        pretax_offset = np.minimum(wages_for_fica, pretax_for_fica)
        nese_se_total = np.where(
            se_total > 0.0,
            se_total * nese_factor,
            se_total,
        )
        batch3_component_total = non_se_total + nese_se_total
        if "employment_income" in sources:
            raw_component_total = raw_component_total - pretax_offset
            batch3_component_total = batch3_component_total - pretax_offset
        selected_component_total = np.where(
            batch3_nese_state, batch3_component_total, raw_component_total
        )
        earned_holder = (
            person.get_holder("ssi_earned_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        ssi_reformed = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            var_obj = person.simulation.tax_benefit_system.variables.get(
                "ssi_earned_income"
            )
            base_obj = _baseline_system.variables.get("ssi_earned_income")
            if var_obj is None or base_obj is None or var_obj.definition_period != YEAR:
                ssi_reformed = True
            else:
                var_fn = var_obj.get_formula(year)
                base_fn = base_obj.get_formula(year)
                var_end = getattr(var_obj, "end", None)
                base_end = getattr(base_obj, "end", None)
                end_changed = var_end != base_end and (
                    var_end is not None and str(var_end) < str(year.start)
                ) != (base_end is not None and str(base_end) < str(year.start))
                abolished = False
                try:
                    abolitions = parameters(year).gov.abolitions
                    abolished = "ssi_earned_income" in abolitions and bool(
                        abolitions["ssi_earned_income"]
                    )
                except Exception:
                    pass
                ssi_reformed = (
                    getattr(var_obj, "is_neutralized", False)
                    or getattr(var_obj, "is_deleted", False)
                    or abolished
                    or end_changed
                    or getattr(var_obj, "defined_for", None)
                    != getattr(base_obj, "defined_for", None)
                    or getattr(var_obj, "default_value", None)
                    != getattr(base_obj, "default_value", None)
                    or getattr(var_obj, "adds", None) != getattr(base_obj, "adds", None)
                    or getattr(var_obj, "subtracts", None)
                    != getattr(base_obj, "subtracts", None)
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
        n_people = len(reported)

        def _ssi_direct_override_mask(holder, var_name):
            if ssi_reformed:
                return np.ones(n_people, dtype=bool)
            if holder is None or year not in holder.get_input_periods(
                branch_name=branch_name
            ):
                return np.zeros(n_people, dtype=bool)
            sim = getattr(person, "simulation", None)
            arr = holder.get_array(year, branch_name=branch_name)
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
                    and holder._get_array_from_storage(year, anc_b) is not None
                ):
                    return np.ones(n_people, dtype=bool)
            recorded_set = getattr(holder, "_ltss_set_inputs", None)
            if recorded_set:
                for anc_b in anc_branches:
                    if (anc_b, year) in recorded_set:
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
                            if pk == year or (
                                pk.unit == YEAR and pk.start.year == year.start.year
                            ):
                                mask[idx] = True
                                any_sit = True
                                break
                    elif default_in_p is not None and (
                        default_in_p == year
                        or (
                            default_in_p.unit == YEAR
                            and default_in_p.start.year == year.start.year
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
                                        ax_p == year
                                        or (
                                            ax_p.unit == YEAR
                                            and ax_p.start.year == year.start.year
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

        ssi_override_mask = _ssi_direct_override_mask(
            earned_holder, "ssi_earned_income"
        )
        # Always evaluate ssi_earned_income when all sources are variables so
        # PolicyEngine's dependency tracker invalidates cached results if a
        # named branch sets an explicit override after initial calculation.
        # Core's ssi_earned_income uses add(), which raises AttributeError when
        # a parameter path is placed in gov.ssa.ssi.income.sources.earned.
        if all_sources_are_vars or np.any(ssi_override_mask):
            try:
                ssi_earned_value = _recover_cents(person("ssi_earned_income", year))
            except AttributeError:
                ssi_earned_value = selected_component_total
                _sh = getattr(person.simulation, "_store_history", None)
                if _sh is not None:
                    from policyengine_core.data_storage.store_history import (
                        next_sequence_number,
                    )

                    _sh.record_store("ssi_earned_income", year, next_sequence_number())
        else:
            ssi_earned_value = selected_component_total
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store("ssi_earned_income", year, next_sequence_number())
        annual_total = where(
            ssi_override_mask, ssi_earned_value, selected_component_total
        )
        annual_default = np.maximum(annual_total / float(MONTHS_IN_YEAR), 0.0)
        res64 = np.asarray(
            where(
                has_direct_override,
                np.maximum(direct_override, 0.0),
                where(use_annual, annual_default, np.maximum(reported, 0.0)),
            ),
            dtype=np.float64,
        )
        sim_ge = getattr(person, "simulation", None)
        if sim_ge is not None:
            ge_h = person.get_holder("medicaid_ltss_gross_earned_income")
            if ge_h is not None:
                c64 = getattr(ge_h, "_ltss_exact64_cache", None)
                if not isinstance(c64, dict):
                    c64 = {}
                    ge_h._ltss_exact64_cache = c64
                if len(c64) > 64:
                    c64.clear()
                c64[
                    (
                        id(sim_ge),
                        branch_name,
                        period,
                        getattr(sim_ge, "_inputs_set", 0),
                        getattr(sim_ge, "_ltss_drop_gen", 0),
                    )
                ] = (res64.astype(np.float32), res64.copy())
                b64 = getattr(ge_h, "_ltss_bound_exact64", None)
                if not isinstance(b64, dict):
                    b64 = {}
                    ge_h._ltss_bound_exact64 = b64
                b64[period] = (res64.astype(np.float32), res64.copy())
        return res64
