from policyengine_us.model_api import *


class medicaid_ltss_assistance_unit_size(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS assistance unit size"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Delaware's assistance unit is derived from the spouses' service "
        "requests or receipt, location, and completed months together in "
        "the same institutional facility (DSSM 20810). A two-person marital "
        "unit requesting or receiving services in the same facility must "
        "use couple budgeting until six completed months there; at six "
        "months the couple's reported "
        "de_medicaid_ltss_post_six_month_budget_election selects individual "
        "or couple budgeting. When that election is NOT_SUPPLIED, the "
        "model uses whichever budget allows more spouses to pass both "
        "income and resource thresholds, choosing individual budgets in "
        "a tie. Outside that same-facility post-six-month window, a "
        "reported election has no effect. Both spouses receive the same "
        "budget. HCBS "
        "spouses requesting or receiving services at the same address use "
        "couple standards without a six-month election. Other Delaware "
        "applicants use an individual budget. This derives the budgeting "
        "unit independently of whether a financial pathway is modeled. "
        "Outside Delaware, supply the separate "
        "medicaid_ltss_non_delaware_assistance_unit_size input: use two only "
        "where both spouses are candidates for a couple budget. Texas "
        "spouses in the same institutional setting are tested as a "
        "couple first; G-6120 requires individual budgets when that "
        "couple exceeds either its income or resource limit. Report one "
        "for separate institutional settings or an individual applicant. "
        "A couple-sized unit with a community-spouse flag is inconsistent "
        "and remains a couple unit so the resource screen fails closed. "
        "The outside-Delaware default zero and "
        "unsupported sizes fail closed. Income and resources are supplied "
        "for each person and combined internally for a couple budget."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.602",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/g-6100-institutional-eligibility-budgets",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-358-436",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=67",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        fbr = parameters(period).gov.ssa.ssi.amount
        resources_limit = parameters(period).gov.ssa.ssi.eligibility.resources.limit

        is_couple = person.marital_unit.nb_persons() == 2
        same_facility = is_couple & person.marital_unit(
            "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
            period,
        )
        months_together = person.marital_unit(
            "medicaid_ltss_spouses_months_in_same_institutional_facility", period
        )
        same_address_hcbs = is_couple & person.marital_unit(
            "medicaid_ltss_spouses_requesting_or_receiving_hcbs_at_same_address",
            period,
        )

        # The fallback compares both candidate budgets without reading any
        # output dependent on the elected unit, avoiding a calculation cycle.
        individual_resources = person(
            "medicaid_ltss_individual_countable_resources", period
        )
        branch_name = getattr(person.simulation, "branch_name", "default")
        indiv_holder = (
            person.get_holder("medicaid_ltss_individual_countable_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        indiv_direct_input = (
            indiv_holder is not None
            and period in indiv_holder.get_input_periods(branch_name=branch_name)
        )
        indiv_reformed = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            var_obj = person.simulation.tax_benefit_system.variables.get(
                "medicaid_ltss_individual_countable_income"
            )
            base_obj = _baseline_system.variables.get(
                "medicaid_ltss_individual_countable_income"
            )
            if var_obj is None or base_obj is None:
                indiv_reformed = True
            else:
                var_fn = var_obj.get_formula(period)
                base_fn = base_obj.get_formula(period)
                indiv_abolished = False
                try:
                    abolitions = parameters(period).gov.abolitions
                    indiv_abolished = (
                        "medicaid_ltss_individual_countable_income" in abolitions
                        and bool(
                            abolitions["medicaid_ltss_individual_countable_income"]
                        )
                    )
                except Exception:
                    pass
                var_end = getattr(var_obj, "end", None)
                base_end = getattr(base_obj, "end", None)
                end_changed = False
                if var_end != base_end:
                    period_start = str(period.start)
                    var_ended = var_end is not None and str(var_end) < period_start
                    base_ended = base_end is not None and str(base_end) < period_start
                    end_changed = var_ended != base_ended
                indiv_reformed = (
                    getattr(var_obj, "is_neutralized", False)
                    or getattr(var_obj, "is_deleted", False)
                    or indiv_abolished
                    or end_changed
                    or getattr(var_obj, "defined_for", None) is not None
                    or (
                        (
                            var_fn is None
                            or getattr(var_obj, "defined_for", None) is not None
                        )
                        and getattr(var_obj, "default_value", 0) != 0
                    )
                    or getattr(var_obj, "adds", None) is not None
                    or getattr(var_obj, "subtracts", None) is not None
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
        reported_unit = person(
            "medicaid_ltss_non_delaware_assistance_unit_size", period
        )
        has_de = bool(np.any(state == state.possible_values.DE))
        has_tx = bool(np.any(state == state.possible_values.TX))
        if not has_de and not has_tx:
            return reported_unit

        has_ok = bool(np.any(state == state.possible_values.OK))

        def _var_is_unmodified_baseline(var_name):
            if getattr(person, "simulation", None) is None:
                return False
            from policyengine_us.system import system as _baseline_system

            v_h = person.get_holder(var_name)
            if v_h is not None and period in v_h.get_input_periods(
                branch_name=branch_name
            ):
                return False
            v_obj = person.simulation.tax_benefit_system.variables.get(var_name)
            b_obj = _baseline_system.variables.get(var_name)
            if v_obj is None or b_obj is None:
                return False
            v_fn = v_obj.get_formula(period)
            b_fn = b_obj.get_formula(period)
            v_abol = False
            try:
                ab = parameters(period).gov.abolitions
                v_abol = var_name in ab and bool(ab[var_name])
            except Exception:
                pass
            v_end = getattr(v_obj, "end", None)
            b_end = getattr(b_obj, "end", None)
            e_changed = False
            if v_end != b_end:
                ps = str(period.start)
                e_changed = (v_end is not None and str(v_end) < ps) != (
                    b_end is not None and str(b_end) < ps
                )
            return not (
                getattr(v_obj, "is_neutralized", False)
                or getattr(v_obj, "is_deleted", False)
                or v_abol
                or e_changed
                or getattr(v_obj, "defined_for", None)
                != getattr(b_obj, "defined_for", None)
                or (
                    (v_fn is None or getattr(v_obj, "defined_for", None) is not None)
                    and getattr(v_obj, "default_value", None)
                    != getattr(b_obj, "default_value", None)
                )
                or getattr(v_obj, "adds", None) != getattr(b_obj, "adds", None)
                or getattr(v_obj, "subtracts", None)
                != getattr(b_obj, "subtracts", None)
                or (
                    v_fn is not b_fn
                    and (
                        v_fn is None
                        or b_fn is None
                        or getattr(v_fn, "__code__", None)
                        != getattr(b_fn, "__code__", None)
                    )
                )
            )

        def _recover_cents_local(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        # In mixed DE/TX + OK simulations, calling QIT-adjusted or countable
        # income invokes ok_medicaid_ltss_income_trust_invalid ->
        # medicaid_ltss_special_income_limit, which cycles if SIL reads
        # assistance_unit_size. Compute each unmodified DE/TX QIT-adjusted
        # component independently without invoking OK's trust check (including
        # exact float64 annual/12 totals for non-DE states matching
        # medicaid_ltss_couple_countable_income bit-for-bit).
        direct_de_tx_qit = None
        if has_ok:
            year = period.this_year
            tbs_vars = (
                person.simulation.tax_benefit_system.variables
                if getattr(person, "simulation", None) is not None
                else {}
            )

            def _var_is_unmod_for_period(var_name, tgt_p):
                if getattr(person, "simulation", None) is None:
                    return False
                from policyengine_us.system import system as _b_sys

                vh = person.get_holder(var_name)
                if vh is not None and tgt_p in vh.get_input_periods(
                    branch_name=branch_name
                ):
                    return False
                vo = tbs_vars.get(var_name)
                bo = _b_sys.variables.get(var_name)
                if vo is None or bo is None:
                    return False
                if getattr(vo, "is_neutralized", False) or getattr(
                    vo, "is_deleted", False
                ):
                    return False
                try:
                    ab_t = parameters(tgt_p).gov.abolitions
                    if var_name in ab_t and bool(ab_t[var_name]):
                        return False
                except Exception:
                    pass
                vfn = vo.get_formula(tgt_p)
                bfn = bo.get_formula(tgt_p)
                if vfn is not bfn and (
                    vfn is None
                    or bfn is None
                    or getattr(vfn, "__code__", None) != getattr(bfn, "__code__", None)
                ):
                    return False
                return (
                    getattr(vo, "defined_for", None) == getattr(bo, "defined_for", None)
                    and (
                        (vfn is not None and getattr(vo, "defined_for", None) is None)
                        or getattr(vo, "default_value", None)
                        == getattr(bo, "default_value", None)
                    )
                    and getattr(vo, "adds", None) == getattr(bo, "adds", None)
                    and getattr(vo, "subtracts", None) == getattr(bo, "subtracts", None)
                )

            def _exact_annual_64_local(var_name):
                val = _recover_cents_local(person(var_name, year))
                if not _var_is_unmod_for_period(var_name, year):
                    return val
                vo = tbs_vars.get(var_name)
                adds_list = getattr(vo, "adds", None) if vo is not None else None
                if (
                    vo is not None
                    and vo.get_formula(year) is None
                    and adds_list
                    and isinstance(adds_list, (list, tuple))
                    and not getattr(vo, "subtracts", None)
                ):
                    tot = np.zeros_like(val, dtype=np.float64)
                    for sub_name in adds_list:
                        if sub_name in tbs_vars:
                            tot = tot + _exact_annual_64_local(sub_name)
                        else:
                            tot = tot + float(
                                person.simulation.tax_benefit_system.parameters.get_child(
                                    sub_name
                                )(year)
                            )
                    return tot
                return val

            _tx_open = person(
                "tx_medicaid_ltss_qit_opening_month_exclusion_applies", period
            )
            _tx_inv_qit = person(
                "tx_medicaid_ltss_qit_opening_month_deposit_invalid", period
            )
            _g_e = np.maximum(
                _recover_cents_local(
                    person("medicaid_ltss_gross_earned_income", period)
                ),
                0.0,
            )
            if _var_is_unmodified_baseline("medicaid_ltss_qit_adjusted_earned_income"):
                _used_ann_e = (
                    (state != state.possible_values.DE)
                    & (
                        person("medicaid_ltss_reported_gross_earned_income", period)
                        == -1
                    )
                    & _var_is_unmodified_baseline("medicaid_ltss_gross_earned_income")
                )
                if np.any(_used_ann_e):
                    _e_sources = parameters(year).gov.ssa.ssi.income.sources.earned
                    _all_e_vars = all(s in tbs_vars for s in _e_sources)
                    _raw_e_sum = np.zeros_like(_g_e, dtype=np.float64)
                    for _src in _e_sources:
                        _v = (
                            _exact_annual_64_local(_src)
                            if _src in tbs_vars
                            else np.full_like(
                                _g_e,
                                float(
                                    person.simulation.tax_benefit_system.parameters.get_child(
                                        _src
                                    )(year)
                                ),
                                dtype=np.float64,
                            )
                        )
                        _raw_e_sum = _raw_e_sum + _v
                    if "employment_income" in _e_sources:
                        _w = np.maximum(
                            _exact_annual_64_local("employment_income"), 0.0
                        )
                        _pt = np.maximum(
                            _exact_annual_64_local("pre_tax_health_insurance_premiums"),
                            0.0,
                        )
                        _raw_e_sum = _raw_e_sum - np.minimum(_w, _pt)
                    _ssi_e_ov = not _var_is_unmod_for_period("ssi_earned_income", year)
                    if _all_e_vars or _ssi_e_ov:
                        try:
                            _ssi_e_val = _recover_cents_local(
                                person("ssi_earned_income", year)
                            )
                        except AttributeError:
                            _ssi_e_val = _raw_e_sum
                    else:
                        _ssi_e_val = _raw_e_sum
                    _ann_g_e = np.maximum(
                        (_ssi_e_val if _ssi_e_ov else _raw_e_sum)
                        / float(MONTHS_IN_YEAR),
                        0.0,
                    )
                    _g_e = where(_used_ann_e, _ann_g_e, _g_e)
                _e_raw_dep = np.maximum(
                    _recover_cents_local(
                        person("medicaid_ltss_earned_income_deposited_to_qit", period)
                    ),
                    0.0,
                )
                _e_ex_dep = np.maximum(
                    _recover_cents_local(
                        person(
                            "medicaid_ltss_exempt_earned_income_deposited_to_qit",
                            period,
                        )
                    ),
                    0.0,
                )
                _e_dep = np.minimum(np.maximum(_e_raw_dep - _e_ex_dep, 0.0), _g_e)
                _e_cov = np.minimum(
                    np.maximum(
                        _recover_cents_local(
                            person("medicaid_ltss_qit_covered_earned_income", period)
                        ),
                        0.0,
                    ),
                    _g_e,
                )
                _e_cov_dep = np.minimum(
                    np.maximum(
                        _recover_cents_local(
                            person(
                                "medicaid_ltss_qit_covered_earned_income_deposited",
                                period,
                            )
                        ),
                        0.0,
                    ),
                    np.minimum(_e_cov, _e_dep),
                )
                _qit_e = where(
                    _tx_inv_qit,
                    _g_e,
                    np.maximum(
                        _g_e - _e_dep - where(_tx_open, _e_cov - _e_cov_dep, 0.0), 0.0
                    ),
                )
            else:
                _qit_e = _recover_cents_local(
                    person("medicaid_ltss_qit_adjusted_earned_income", period)
                )

            _g_u = np.maximum(
                _recover_cents_local(
                    person("medicaid_ltss_gross_unearned_income", period)
                ),
                0.0,
            )
            _u_dep = np.zeros_like(_g_u, dtype=np.float64)
            if _var_is_unmodified_baseline(
                "medicaid_ltss_qit_adjusted_unearned_income"
            ):
                _used_ann_u = (
                    (state != state.possible_values.DE)
                    & (
                        person("medicaid_ltss_reported_gross_unearned_income", period)
                        == -1
                    )
                    & _var_is_unmodified_baseline("medicaid_ltss_gross_unearned_income")
                )
                if np.any(_used_ann_u):
                    _u_sources = parameters(year).gov.ssa.ssi.income.sources.unearned
                    _raw_u_sum = np.zeros_like(_g_u, dtype=np.float64)
                    for _src in _u_sources:
                        _v = (
                            _exact_annual_64_local(_src)
                            if _src in tbs_vars
                            else np.full_like(
                                _g_u,
                                float(
                                    person.simulation.tax_benefit_system.parameters.get_child(
                                        _src
                                    )(year)
                                ),
                                dtype=np.float64,
                            )
                        )
                        _raw_u_sum = _raw_u_sum + np.maximum(_v, 0.0)
                    _ssi_u_ov = not _var_is_unmod_for_period(
                        "ssi_unearned_income", year
                    )
                    _ssi_u_val = _recover_cents_local(
                        person("ssi_unearned_income", year)
                    )
                    _ann_g_u = np.maximum(
                        (_ssi_u_val if _ssi_u_ov else _raw_u_sum)
                        / float(MONTHS_IN_YEAR),
                        0.0,
                    )
                    _g_u = where(_used_ann_u, _ann_g_u, _g_u)
                _u_raw_dep = np.maximum(
                    _recover_cents_local(
                        person("medicaid_ltss_unearned_income_deposited_to_qit", period)
                    ),
                    0.0,
                )
                _u_ex_dep = np.maximum(
                    _recover_cents_local(
                        person(
                            "medicaid_ltss_exempt_unearned_income_deposited_to_qit",
                            period,
                        )
                    ),
                    0.0,
                )
                _u_dep = np.minimum(np.maximum(_u_raw_dep - _u_ex_dep, 0.0), _g_u)
                _u_cov = np.minimum(
                    np.maximum(
                        _recover_cents_local(
                            person("medicaid_ltss_qit_covered_unearned_income", period)
                        ),
                        0.0,
                    ),
                    _g_u,
                )
                _u_cov_dep = np.minimum(
                    np.maximum(
                        _recover_cents_local(
                            person(
                                "medicaid_ltss_qit_covered_unearned_income_deposited",
                                period,
                            )
                        ),
                        0.0,
                    ),
                    np.minimum(_u_cov, _u_dep),
                )
                _qit_u = where(
                    _tx_inv_qit,
                    _g_u,
                    np.maximum(
                        _g_u - _u_dep - where(_tx_open, _u_cov - _u_cov_dep, 0.0), 0.0
                    ),
                )
            else:
                _qit_u = _recover_cents_local(
                    person("medicaid_ltss_qit_adjusted_unearned_income", period)
                )

            if _var_is_unmodified_baseline(
                "medicaid_ltss_qit_adjusted_needs_based_income"
            ):
                _g_u_for_nb = np.maximum(
                    _recover_cents_local(
                        person("medicaid_ltss_gross_unearned_income", period)
                    ),
                    0.0,
                )
                _g_nb = np.minimum(
                    np.maximum(
                        _recover_cents_local(
                            person("medicaid_ltss_needs_based_income", period)
                        ),
                        0.0,
                    ),
                    _g_u_for_nb,
                )
                _nb_u_dep_cap = np.minimum(
                    np.maximum(
                        _recover_cents_local(
                            person(
                                "medicaid_ltss_unearned_income_deposited_to_qit",
                                period,
                            )
                        ),
                        0.0,
                    ),
                    _g_u_for_nb,
                )
                _nb_dep = np.minimum(
                    np.maximum(
                        _recover_cents_local(
                            person(
                                "medicaid_ltss_needs_based_income_deposited_to_qit",
                                period,
                            )
                        ),
                        0.0,
                    ),
                    np.minimum(_g_nb, _nb_u_dep_cap),
                )
                _qit_nb = np.minimum(np.maximum(_g_nb - _nb_dep, 0.0), _qit_u)
            else:
                _qit_nb = _recover_cents_local(
                    person("medicaid_ltss_qit_adjusted_needs_based_income", period)
                )

            direct_de_tx_qit = (_qit_e, _qit_u, _qit_nb)
            if _var_is_unmodified_baseline(
                "medicaid_ltss_excluded_impairment_related_work_expenses"
            ):
                _irwe_elig = (
                    person("meets_ssi_disability_criteria", period.this_year)
                    & ~person("is_blind", period.this_year)
                    & (
                        (
                            person("age", period.this_year)
                            < parameters(period).gov.ssa.ssi.eligibility.aged_threshold
                        )
                        | person(
                            "medicaid_ltss_received_disability_payments_before_age_65",
                            period,
                        )
                    )
                )
                _irwe_raw = np.maximum(
                    _recover_cents_local(
                        person("medicaid_ltss_impairment_related_work_expenses", period)
                    ),
                    0.0,
                )
                _direct_irwe_person = where(
                    _irwe_elig, np.minimum(_irwe_raw, _qit_e), 0.0
                )
            else:
                _direct_irwe_person = _recover_cents_local(
                    person(
                        "medicaid_ltss_excluded_impairment_related_work_expenses",
                        period,
                    )
                )
        else:
            _direct_irwe_person = None

        if direct_de_tx_qit is not None and _var_is_unmodified_baseline(
            "medicaid_ltss_couple_countable_income"
        ):
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store(
                    "medicaid_ltss_couple_countable_income",
                    period,
                    next_sequence_number(),
                )
            _q_e, _q_u, _q_nb = direct_de_tx_qit
            _c_e = person.marital_unit.sum(_q_e)
            _c_u = person.marital_unit.sum(_q_u)
            _c_nb = person.marital_unit.sum(_q_nb)
            _ssi_x = parameters(period).gov.ssa.ssi.income.exclusions
            _c_ud = np.minimum(np.maximum(_c_u - _c_nb, 0.0), float(_ssi_x.general))
            _c_rg = np.maximum(float(_ssi_x.general) - _c_ud, 0.0)
            _c_irwe = person.marital_unit.sum(_direct_irwe_person)
            _c_ce = np.maximum(_c_e - _c_rg - float(_ssi_x.earned) - _c_irwe, 0.0) * (
                1.0 - float(_ssi_x.earned_share)
            )
            _de_cpl = _c_u - _c_ud + _c_ce
            if has_tx:
                if _var_is_unmodified_baseline(
                    "tx_medicaid_ltss_excluded_interest_and_dividends"
                ):
                    _tx_inv = np.maximum(
                        _recover_cents_local(
                            person("medicaid_ltss_interest_income", period)
                        ),
                        0.0,
                    ) + np.maximum(
                        _recover_cents_local(
                            person("medicaid_ltss_dividend_income", period)
                        ),
                        0.0,
                    )
                    _tx_cnt = np.maximum(
                        _recover_cents_local(
                            person(
                                "tx_medicaid_ltss_countable_interest_and_dividends",
                                period,
                            )
                        ),
                        0.0,
                    )
                    _tx_ex_p = _recover_cents_local(
                        np.asarray(
                            where(
                                state == state.possible_values.TX,
                                np.minimum(np.maximum(_tx_inv - _tx_cnt, 0.0), _q_u),
                                0.0,
                            ),
                            dtype=np.float32,
                        )
                    )
                else:
                    _tx_ex_p = _recover_cents_local(
                        person(
                            "tx_medicaid_ltss_excluded_interest_and_dividends", period
                        )
                    )
                _tx_ex = person.marital_unit.sum(_tx_ex_p)
            else:
                _tx_ex = 0.0
            _direct_couple_income = np.asarray(
                where(
                    state == state.possible_values.DE,
                    _de_cpl,
                    np.maximum(_c_e + _c_u - _tx_ex, 0.0),
                ),
                dtype=np.float32,
            )
        else:
            _direct_couple_income = None

        if has_de:
            if (
                not np.any(
                    (state == state.possible_values.ID)
                    | (state == state.possible_values.AZ)
                    | (state == state.possible_values.OK)
                )
                or indiv_direct_input
                or indiv_reformed
            ):
                individual_income = person(
                    "medicaid_ltss_individual_countable_income", period
                )
            else:
                if getattr(person, "simulation", None) is not None:
                    _sh = getattr(person.simulation, "_store_history", None)
                    if _sh is not None:
                        from policyengine_core.data_storage.store_history import (
                            next_sequence_number,
                        )

                        _sh.record_store(
                            "medicaid_ltss_individual_countable_income",
                            period,
                            next_sequence_number(),
                        )

                # Compute Delaware's individual SSI-disregard budget in float64
                # with exact cent recovery matching
                # medicaid_ltss_individual_countable_income so mixed ID/AZ/OK+DE
                # simulations never diverge or create a cycle.
                ssi_excl = parameters(period).gov.ssa.ssi.income.exclusions
                if direct_de_tx_qit is not None:
                    de_e, de_u, de_nb = direct_de_tx_qit
                    de_irwe = _direct_irwe_person
                else:
                    de_e = _recover_cents_local(
                        person("medicaid_ltss_qit_adjusted_earned_income", period)
                    )
                    de_u = _recover_cents_local(
                        person("medicaid_ltss_qit_adjusted_unearned_income", period)
                    )
                    de_nb = _recover_cents_local(
                        person("medicaid_ltss_qit_adjusted_needs_based_income", period)
                    )
                    de_irwe = _recover_cents_local(
                        person(
                            "medicaid_ltss_excluded_impairment_related_work_expenses",
                            period,
                        )
                    )
                de_u_dis = np.minimum(
                    np.maximum(de_u - de_nb, 0.0), float(ssi_excl.general)
                )
                de_rem_gen = np.maximum(float(ssi_excl.general) - de_u_dis, 0.0)
                de_ce = np.maximum(
                    de_e - de_rem_gen - float(ssi_excl.earned) - de_irwe, 0.0
                ) * (1.0 - float(ssi_excl.earned_share))
                de_ord = de_u - de_u_dis + de_ce
                de_gross = de_e + de_u
                de_cs = de_gross - np.minimum(
                    np.maximum(de_gross - de_nb, 0.0), float(ssi_excl.general)
                )
                individual_income = np.asarray(
                    where(
                        person("medicaid_ltss_has_community_spouse", period),
                        de_cs,
                        de_ord,
                    ),
                    dtype=np.float32,
                )
            individual_passes = (
                individual_income <= p.de.special_income_limit.rate * fbr.individual
            ) & (individual_resources <= resources_limit.individual)
            individual_eligible_spouses = person.marital_unit.sum(individual_passes)
            couple_income = (
                _direct_couple_income
                if _direct_couple_income is not None
                else person("medicaid_ltss_couple_countable_income", period)
            )
            couple_resources = person.marital_unit.sum(individual_resources)
            couple_passes = (
                couple_income <= p.de.special_income_limit.rate * fbr.couple
            ) & (couple_resources <= resources_limit.couple)
            couple_eligible_spouses = 2 * couple_passes
            favorable_couple_budget = (
                couple_eligible_spouses > individual_eligible_spouses
            )
            election = person.marital_unit(
                "de_medicaid_ltss_post_six_month_budget_election", period
            )
            election_values = election.possible_values
            elected_couple_budget = select(
                [
                    election == election_values.INDIVIDUAL,
                    election == election_values.COUPLE,
                ],
                [False, True],
                default=favorable_couple_budget,
            )
            # DSSM 20810 allows an election only after six completed months in
            # the same facility; mandatory institutional and HCBS units prevail.
            institutional_couple = same_facility & (
                (months_together < p.de.assistance_unit.same_facility_election_months)
                | elected_couple_budget
            )
            delaware_unit = where(same_address_hcbs | institutional_couple, 2, 1)
        else:
            delaware_unit = np.ones(person.count, dtype=np.int32)
            couple_income = (
                _direct_couple_income
                if _direct_couple_income is not None
                else person("medicaid_ltss_couple_countable_income", period)
            )
            couple_resources = person.marital_unit.sum(individual_resources)

        if has_tx:
            texas_couple_limit = (
                p.tx.special_income_limit.rate
                * fbr.individual
                * p.tx.special_income_limit.couple_multiplier
            )

            def _recover_cents(values):
                arr32 = np.asarray(values, dtype=np.float32)
                arr64 = arr32.astype(np.float64)
                rounded = np.round(arr64, 2)
                half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
                return np.where(
                    np.abs(arr64 - rounded) <= half_ulp * 1.01, rounded, arr64
                )

            texas_couple_passes = (
                _recover_cents(couple_income) <= _recover_cents(texas_couple_limit)
            ) & (couple_resources <= resources_limit.couple)
            # G-6120: an ineligible institutional couple receives two individual
            # budgets. A community-spouse flag contradicts that couple contract.
            texas_fallback = (
                (state == state.possible_values.TX)
                & (reported_unit == 2)
                & ~person("medicaid_ltss_has_community_spouse", period)
                & ~texas_couple_passes
            )
            outside_delaware_unit = where(texas_fallback, 1, reported_unit)
        else:
            outside_delaware_unit = reported_unit
        return where(
            state == state.possible_values.DE, delaware_unit, outside_delaware_unit
        )
