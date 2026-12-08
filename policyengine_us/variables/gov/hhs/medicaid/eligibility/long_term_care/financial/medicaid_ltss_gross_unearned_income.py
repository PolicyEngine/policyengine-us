from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial._entered_ssi_unearned_income import (
    sources_added_to_entered_ssi_unearned_income,
)
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)


def _recover_cents_unearned(values):
    arr32 = np.asarray(values, dtype=np.float32)
    arr64 = arr32.astype(np.float64)
    rounded = np.round(arr64, 2)
    half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
    return np.where(
        (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
        rounded,
        arr64,
    )


def _annual_unearned_total64(person, year, parameters, shape_ref):
    """Return exact float64 annual SSI-basis gross unearned income total."""
    sources = ssi_gross_unearned_sources(parameters, year)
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
        val = _recover_cents_unearned(person(var_name, year))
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

    component_total = np.zeros_like(shape_ref, dtype=np.float64)
    for source in sources:
        if source in tbs_vars:
            val = _exact_annual_64(source)
        else:
            val = np.full_like(
                shape_ref,
                float(
                    person.simulation.tax_benefit_system.parameters.get_child(source)(
                        year
                    )
                ),
                dtype=np.float64,
            )
        component_total = component_total + np.maximum(val, 0.0)
    unearned_holder = (
        person.get_holder("ssi_unearned_income")
        if getattr(person, "simulation", None) is not None
        else None
    )
    ssi_reformed = False
    if getattr(person, "simulation", None) is not None:
        from policyengine_us.system import system as _baseline_system

        var_obj = person.simulation.tax_benefit_system.variables.get(
            "ssi_unearned_income"
        )
        base_obj = _baseline_system.variables.get("ssi_unearned_income")
        if var_obj is None or base_obj is None:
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
                abolished = "ssi_unearned_income" in abolitions and bool(
                    abolitions["ssi_unearned_income"]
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
    ssi_overridden = (
        unearned_holder is not None
        and year in unearned_holder.get_input_periods(branch_name=branch_name)
    ) or ssi_reformed
    ssi_unearned_value = _recover_cents_unearned(person("ssi_unearned_income", year))
    added_sources = sources_added_to_entered_ssi_unearned_income(
        person, year, parameters
    )
    if added_sources:
        ssi_unearned_value = np.maximum(ssi_unearned_value, 0.0)
        for source in added_sources:
            ssi_unearned_value = ssi_unearned_value + np.maximum(
                _exact_annual_64(source), 0.0
            )
    if ssi_overridden or not all_sources_are_vars:
        return ssi_unearned_value
    return component_total


class medicaid_ltss_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS gross monthly unearned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own monthly unearned income before Medicaid LTSS "
        "income exclusions or qualified income trust deposits. Defaults "
        "to one twelfth of the existing gross SSI unearned-income sources, "
        "including pensions and Social Security, without SSI exclusions "
        "or spousal deeming. A nonnegative "
        "medicaid_ltss_reported_gross_unearned_income supplies the actual "
        "month's amount for that person. Unspecified people retain the "
        "annual-source default independently of other people's monthly "
        "reports. Each spouse reports their own income; the model "
        "combines it when couple budgeting applies. Because PolicyEngine "
        "Core stores currency inputs in float32, annual inputs exceeding "
        "$131,072 lose sub-cent precision before division by 12; supply "
        "medicaid_ltss_reported_gross_unearned_income directly for exact "
        "monthly cent boundaries at high income levels."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"

    def formula(person, period, parameters):
        direct_override = _recover_cents_unearned(
            person("medicaid_ltss_gross_unearned_income_override", period)
        )
        has_direct_override = direct_override >= 0
        reported = _recover_cents_unearned(
            person("medicaid_ltss_reported_gross_unearned_income", period)
        )
        state_u = person.household("state_code", period)
        states_u = state_u.possible_values
        batch4_state_u = (
            (state_u == states_u.AZ)
            | (state_u == states_u.TN)
            | (state_u == states_u.NM)
        )
        sim_u = getattr(person, "simulation", None)
        bn_u = (
            getattr(sim_u, "branch_name", "default") if sim_u is not None else "default"
        )
        rep_u_v = (
            sim_u.tax_benefit_system.variables.get(
                "medicaid_ltss_reported_gross_unearned_income"
            )
            if sim_u is not None
            else None
        )
        rep_u_h = (
            person.get_holder("medicaid_ltss_reported_gross_unearned_income")
            if sim_u is not None
            else None
        )
        rep_u_reformed = rep_u_v is not None and (
            (
                rep_u_v.get_formula(period) is not None
                and not _ltss_formula_returned_none(sim_u, rep_u_h, period)
            )
            or (
                rep_u_v.get_formula(period) is None
                and (
                    bool(getattr(rep_u_v, "adds", None))
                    or bool(getattr(rep_u_v, "subtracts", None))
                )
            )
        )
        if not rep_u_reformed and sim_u is not None:
            rep_u_in = (
                rep_u_h.get_input_periods(branch_name=bn_u)
                if rep_u_h is not None
                else ()
            )
            if period not in rep_u_in and period.this_year not in rep_u_in:
                reported = where(batch4_state_u, -1.0, reported)
        use_annual = (~has_direct_override) & (reported == -1)
        if not use_annual.any():
            return np.where(
                has_direct_override,
                np.maximum(direct_override, 0.0),
                np.maximum(reported, 0.0),
            )
        year = period.this_year
        tbs_vars = (
            person.simulation.tax_benefit_system.variables
            if getattr(person, "simulation", None) is not None
            else {}
        )
        branch_name = getattr(person.simulation, "branch_name", "default")
        unearned_holder = (
            person.get_holder("ssi_unearned_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        ssi_reformed = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            var_obj = tbs_vars.get("ssi_unearned_income")
            base_obj = _baseline_system.variables.get("ssi_unearned_income")
            if var_obj is None or base_obj is None:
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
                    abolished = "ssi_unearned_income" in abolitions and bool(
                        abolitions["ssi_unearned_income"]
                    )
                except Exception:
                    pass
                ssi_reformed = (
                    getattr(var_obj, "is_neutralized", False)
                    or getattr(var_obj, "is_deleted", False)
                    or abolished
                    or end_changed
                    or getattr(var_obj, "definition_period", None)
                    != getattr(base_obj, "definition_period", None)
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
        if ssi_reformed:
            ssi_var_cur = tbs_vars.get("ssi_unearned_income")
            if (
                not (
                    unearned_holder is not None
                    and year
                    in unearned_holder.get_input_periods(branch_name=branch_name)
                )
                and ssi_var_cur is not None
                and getattr(ssi_var_cur, "definition_period", None) == MONTH
            ):
                yr_num = year.start.year
                ssi_unearned_value = np.zeros_like(reported, dtype=np.float64)
                for m_i in range(1, 13):
                    ssi_unearned_value = ssi_unearned_value + _recover_cents_unearned(
                        person("ssi_unearned_income", f"{yr_num}-{m_i:02d}")
                    )
            else:
                ssi_unearned_value = _recover_cents_unearned(
                    person("ssi_unearned_income", year)
                )
            annual_default = np.maximum(ssi_unearned_value / float(MONTHS_IN_YEAR), 0.0)
            return where(
                has_direct_override,
                np.maximum(direct_override, 0.0),
                where(use_annual, annual_default, np.maximum(reported, 0.0)),
            )
        # SSI's list leaves out interest and dividends (20 CFR
        # 416.1124(c)(22)). Each state's long-term care rule decides whether
        # they count, so gross income keeps them.
        sources = ssi_gross_unearned_sources(parameters, year)
        all_sources_are_vars = all(source in tbs_vars for source in sources)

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
            val = _recover_cents_unearned(person(var_name, year))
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

        n_people = len(reported)

        def _ssi_direct_override_mask(holder, var_name):
            if ssi_reformed or not all_sources_are_vars:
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
            unearned_holder, "ssi_unearned_income"
        )
        component_total = np.zeros_like(reported, dtype=np.float64)
        if np.any(use_annual & (~ssi_override_mask)):
            for source in sources:
                # Under SSI rules (20 CFR 416.1121; POMS SI 00830.505), net rental
                # losses cannot offset unrelated unearned income such as pensions.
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
                component_total = component_total + np.maximum(val, 0.0)
        # Always evaluate ssi_unearned_income so PolicyEngine's dependency
        # tracker invalidates cached results if a named branch sets an
        # explicit override after initial calculation.
        ssi_unearned_value = _recover_cents_unearned(
            person("ssi_unearned_income", year)
        )
        # An entered ssi_unearned_income leaves out the sources SSI excludes,
        # so they are added to it as they are summed by source.
        added_sources = sources_added_to_entered_ssi_unearned_income(
            person, year, parameters
        )
        if added_sources and np.any(use_annual & ssi_override_mask):
            ssi_unearned_value = np.maximum(ssi_unearned_value, 0.0)
            for source in added_sources:
                ssi_unearned_value = ssi_unearned_value + np.maximum(
                    _exact_annual_64(source), 0.0
                )
        annual_total = where(ssi_override_mask, ssi_unearned_value, component_total)
        annual_default = np.maximum(annual_total / float(MONTHS_IN_YEAR), 0.0)
        return where(
            has_direct_override,
            np.maximum(direct_override, 0.0),
            where(use_annual, annual_default, np.maximum(reported, 0.0)),
        )
