from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial._entered_ssi_unearned_income import (
    annualized_ltss_unearned_source,
    entered_ssi_unearned_income_mask,
    sources_added_to_entered_ssi_unearned_income,
)


class ok_medicaid_ltss_income_trust_invalid(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma Medicaid Income Pension Trust invalid"
    definition_period = MONTH
    documentation = (
        "Under Okla. Admin. Code § 317:35-5-41.6(a)(6)(B)(i) and (iii), an "
        "Oklahoma Medicaid Income Pension Trust (MIPT) requires that all "
        "monthly countable income be paid into the trust (partial deposits do "
        "not comply) and that pre-trust monthly countable income be strictly "
        "above the 300% SSI special income limit ($2,982 in 2026) and strictly "
        "less than the statewide average monthly nursing-facility cost ceiling "
        "on OKDHS Appendix C-1, Schedule VIII.B.1 ($7,535 Jan–Jun 2026; $7,637 "
        "effective July 1, 2026 under SPA OK-26-0013). "
        "When any QIT deposit is reported for an Oklahoma applicant, this "
        "variable invalidates the trust if pre-trust countable income does not "
        "exceed the special income limit ($2,982), reaches or exceeds the "
        "ceiling, or if total deposits fall short of pre-trust countable "
        "income (excluding non-income VA Aid & Attendance and federal "
        "non-income payments). Under federal statute 42 U.S.C. § 1396p(d)(4)(B)(ii) "
        "(governing over narrower post-establishment payback wording in OAC "
        "317:35-5-41.6(a)(6)(B)(vii); conflict "
        "us-ok:medicaid-ltss-mipt-payback-scope), callers should report MIPT "
        "deposits only for trusts whose payback clause repays total Medicaid "
        "paid on behalf of the individual upon death, up to the remaining "
        "balance in the trust."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-317-35-5-41.6",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-317-35-5-42",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
    )

    def formula_2026_01_01(person, period, parameters):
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

        state = person.household("state_code", period)
        states = state.possible_values
        if not np.any(state == states.OK):
            return np.zeros(person.count, dtype=bool)
        p_ok = parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.ok
        ceiling = float(p_ok.income_trust.maximum_monthly_income)
        ssi_fbr = float(parameters(period).gov.ssa.ssi.amount.individual)
        ok_sil_base = round(ssi_fbr * float(p_ok.special_income_limit.rate), 2)
        sim_sil = getattr(person, "simulation", None)
        sil_direct = False
        sil_reformed = False
        sil_h = None
        sil_b = "default"
        sil_abolished = False
        try:
            ab_ok = parameters(period).gov.abolitions
            sil_abolished = "medicaid_ltss_special_income_limit" in ab_ok and bool(
                ab_ok["medicaid_ltss_special_income_limit"]
            )
        except Exception:
            pass
        if sim_sil is not None:
            from policyengine_us.system import system as _baseline_system

            sil_h = person.get_holder("medicaid_ltss_special_income_limit")
            sil_b = getattr(sim_sil, "branch_name", "default")
            sil_direct = sil_h is not None and period in sil_h.get_input_periods(
                branch_name=sil_b
            )
            sil_v = sim_sil.tax_benefit_system.variables.get(
                "medicaid_ltss_special_income_limit"
            )
            sil_base_v = _baseline_system.variables.get(
                "medicaid_ltss_special_income_limit"
            )
            sil_fn = sil_v.get_formula(period) if sil_v is not None else None
            sil_base_fn = (
                sil_base_v.get_formula(period) if sil_base_v is not None else None
            )
            sil_v_end = getattr(sil_v, "end", None) if sil_v is not None else None
            sil_b_end = (
                getattr(sil_base_v, "end", None) if sil_base_v is not None else None
            )
            sil_end_changed = sil_v_end != sil_b_end and (
                sil_v_end is not None and str(sil_v_end) < str(period.start)
            ) != (sil_b_end is not None and str(sil_b_end) < str(period.start))
            sil_reformed = (
                sil_abolished
                or sil_end_changed
                or sil_v is None
                or sil_base_v is None
                or getattr(sil_v, "is_neutralized", False)
                or getattr(sil_v, "is_deleted", False)
                or getattr(sil_v, "adds", None) is not None
                or getattr(sil_v, "subtracts", None) is not None
                or getattr(sil_v, "defined_for", None)
                != getattr(sil_base_v, "defined_for", None)
                or getattr(sil_v, "default_value", None)
                != getattr(sil_base_v, "default_value", None)
                or (
                    sil_fn is not sil_base_fn
                    and (
                        sil_fn is None
                        or sil_base_fn is None
                        or getattr(sil_fn, "__code__", None)
                        != getattr(sil_base_fn, "__code__", None)
                    )
                )
            )
        # In baseline (unreformed, no direct input), Oklahoma's special income
        # limit is ok_sil_base directly without calling medicaid_ltss_special_income_limit
        # (which depends on assistance_unit_size and would cycle in mixed DE/OK
        # batches under QIT reforms). Core's abolition check takes precedence over
        # direct inputs; for non-abolished direct inputs read the holder array
        # directly; for reformed formulas (including metadata-only defined_for /
        # default_value reforms) evaluate directly and fall back to ok_sil_base
        # only if the reform itself cycles.
        if sil_abolished:
            ok_sil = float(getattr(sil_v, "default_value", 0.0))
        elif sil_direct and sil_h is not None:
            direct_arr = sil_h.get_array(period, branch_name=sil_b)
            if direct_arr is not None:
                ok_sil = _recover_cents(direct_arr)
            else:
                ok_sil = ok_sil_base
        elif sil_reformed:
            from policyengine_core.errors import CycleError

            try:
                ok_sil = _recover_cents(
                    person("medicaid_ltss_special_income_limit", period)
                )
            except CycleError:
                ok_sil = ok_sil_base
        else:
            ok_sil = ok_sil_base

        earned_64 = np.maximum(
            _recover_cents(person("medicaid_ltss_gross_earned_income", period)), 0.0
        )
        unearned_64 = np.maximum(
            _recover_cents(person("medicaid_ltss_gross_unearned_income", period)), 0.0
        )
        # When annual SSI earned/unearned sources drive gross monthly income,
        # sum the exact float64 annual components before dividing by 12 so
        # exact monthly ceiling sums (e.g. $12,000.01 + $79,643.99 = $91,644 /
        # 12 = $7,637.00) do not fall below the strict ceiling via separate
        # float32 monthly rounding.
        gross_total_64 = earned_64 + unearned_64
        rep_e = _recover_cents(
            person("medicaid_ltss_reported_gross_earned_income", period)
        )
        rep_u = _recover_cents(
            person("medicaid_ltss_reported_gross_unearned_income", period)
        )
        sim_cur = getattr(person, "simulation", None)
        b_cur = (
            getattr(sim_cur, "branch_name", "default")
            if sim_cur is not None
            else "default"
        )
        ge_h = (
            person.get_holder("medicaid_ltss_gross_earned_income")
            if sim_cur is not None
            else None
        )
        gu_h = (
            person.get_holder("medicaid_ltss_gross_unearned_income")
            if sim_cur is not None
            else None
        )
        direct_gross_e = ge_h is not None and period in ge_h.get_input_periods(
            branch_name=b_cur
        )
        direct_gross_u = gu_h is not None and period in gu_h.get_input_periods(
            branch_name=b_cur
        )
        use_ann_e = (
            (rep_e == -1)
            & (person("medicaid_ltss_gross_earned_income_override", period) < 0)
            & (not direct_gross_e)
        )
        use_ann_u = (
            (rep_u == -1)
            & (person("medicaid_ltss_gross_unearned_income_override", period) < 0)
            & (not direct_gross_u)
        )
        if (
            np.any((state == state.possible_values.OK) & (use_ann_e | use_ann_u))
            and getattr(person, "simulation", None) is not None
        ):
            year = period.this_year
            tbs_vars = person.simulation.tax_benefit_system.variables
            branch_name = getattr(person.simulation, "branch_name", "default")
            from policyengine_us.system import system as _baseline_system

            def _exact_ann_64(var_name):
                val = _recover_cents(person(var_name, year))
                h = person.get_holder(var_name)
                if h is not None and year in h.get_input_periods(
                    branch_name=branch_name
                ):
                    return val
                v_obj = tbs_vars.get(var_name)
                b_obj = _baseline_system.variables.get(var_name)
                if v_obj is None or b_obj is None:
                    return val
                if getattr(v_obj, "is_neutralized", False) or getattr(
                    v_obj, "is_deleted", False
                ):
                    return val
                if v_obj.definition_period != year.unit:
                    return val
                try:
                    ab = parameters(year).gov.abolitions
                    if var_name in ab and bool(ab[var_name]):
                        return val
                except Exception:
                    pass
                if (
                    v_obj.get_formula(year) is None
                    and getattr(v_obj, "adds", None) == getattr(b_obj, "adds", None)
                    and not getattr(v_obj, "subtracts", None)
                    and getattr(v_obj, "defined_for", None)
                    == getattr(b_obj, "defined_for", None)
                ):
                    adds_list = getattr(v_obj, "adds", None)
                    if adds_list and isinstance(adds_list, (list, tuple)):
                        tot = np.zeros_like(val, dtype=np.float64)
                        for sub in adds_list:
                            if sub in tbs_vars:
                                sub_v = tbs_vars[sub]
                                if sub_v.entity.key != "person":
                                    tot = tot + _recover_cents(
                                        person.simulation.calculate(
                                            sub, year, map_to="person"
                                        )
                                    )
                                else:
                                    tot = tot + _exact_ann_64(sub)
                            else:
                                tot = tot + float(
                                    person.simulation.tax_benefit_system.parameters.get_child(
                                        sub
                                    )(year)
                                )
                        return tot
                return val

            def _is_unmodified_baseline(var_name, p_check):
                v_obj = tbs_vars.get(var_name)
                b_obj = _baseline_system.variables.get(var_name)
                if v_obj is None or b_obj is None:
                    return False
                if getattr(v_obj, "is_neutralized", False) or getattr(
                    v_obj, "is_deleted", False
                ):
                    return False
                if v_obj.definition_period != p_check.unit:
                    return False
                try:
                    ab = parameters(p_check).gov.abolitions
                    if var_name in ab and bool(ab[var_name]):
                        return False
                except Exception:
                    pass
                v_fn = v_obj.get_formula(p_check)
                b_fn = b_obj.get_formula(p_check)
                if v_fn is not b_fn and (
                    v_fn is None
                    or b_fn is None
                    or getattr(v_fn, "__code__", None)
                    != getattr(b_fn, "__code__", None)
                ):
                    return False
                return (
                    getattr(v_obj, "adds", None) == getattr(b_obj, "adds", None)
                    and getattr(v_obj, "subtracts", None)
                    == getattr(b_obj, "subtracts", None)
                    and getattr(v_obj, "defined_for", None)
                    == getattr(b_obj, "defined_for", None)
                )

            ssi_e_h = person.get_holder("ssi_earned_income")
            has_ssi_e_in = ssi_e_h is not None and year in ssi_e_h.get_input_periods(
                branch_name=branch_name
            )
            ssi_e_reformed = not _is_unmodified_baseline("ssi_earned_income", year)
            ssi_u_reformed = not _is_unmodified_baseline("ssi_unearned_income", year)
            gross_e_reformed = not _is_unmodified_baseline(
                "medicaid_ltss_gross_earned_income", period
            )
            gross_u_reformed = not _is_unmodified_baseline(
                "medicaid_ltss_gross_unearned_income", period
            )
            use_ann_e = use_ann_e & (not gross_e_reformed)
            use_ann_u = use_ann_u & (not gross_u_reformed)
            ann_e = np.zeros_like(earned_64, dtype=np.float64)
            if np.any(use_ann_e):
                if has_ssi_e_in or ssi_e_reformed:
                    ann_e = np.maximum(
                        _recover_cents(person("ssi_earned_income", year)), 0.0
                    )
                else:
                    earned_sources = parameters(year).gov.ssa.ssi.income.sources.earned
                    e_tot = np.zeros_like(earned_64, dtype=np.float64)
                    for src in earned_sources:
                        e_tot = e_tot + (
                            _exact_ann_64(src)
                            if src in tbs_vars
                            else float(
                                person.simulation.tax_benefit_system.parameters.get_child(
                                    src
                                )(year)
                            )
                        )
                    if "employment_income" in earned_sources:
                        wages_64 = np.maximum(_exact_ann_64("employment_income"), 0.0)
                        # OAC 317:35-5-42(b)(9)(A) counts wages before cafeteria
                        # plan deductions, so health savings account
                        # contributions and dependent care benefits stay in. It
                        # doesn't count medical insurance secured through the
                        # employer, and (c)(1) leaves out premiums somebody else
                        # pays directly.
                        pretax_64 = np.maximum(
                            _exact_ann_64("pre_tax_health_insurance_premiums"), 0.0
                        ) + np.maximum(
                            _exact_ann_64(
                                "s_corp_shareholder_health_insurance_premiums"
                            ),
                            0.0,
                        )
                        e_tot = e_tot - np.minimum(wages_64, pretax_64)
                    ann_e = np.maximum(e_tot, 0.0)
            ann_u = np.zeros_like(unearned_64, dtype=np.float64)
            if np.any(use_ann_u):
                if ssi_u_reformed:
                    ann_u = np.maximum(
                        _recover_cents(person("ssi_unearned_income", year)), 0.0
                    )
                else:
                    entered_ssi = entered_ssi_unearned_income_mask(person, year)
                    if np.any(use_ann_u & (~entered_ssi)):
                        for src in ssi_gross_unearned_sources(parameters, year):
                            val_u = (
                                _exact_ann_64(src)
                                if src in tbs_vars
                                else np.full_like(
                                    unearned_64,
                                    float(
                                        person.simulation.tax_benefit_system.parameters.get_child(
                                            src
                                        )(year)
                                    ),
                                )
                            )
                            ann_u = ann_u + np.maximum(val_u, 0.0)
                    if np.any(use_ann_u & entered_ssi):
                        entered_total = np.maximum(
                            _recover_cents(person("ssi_unearned_income", year)), 0.0
                        )
                        for src in sources_added_to_entered_ssi_unearned_income(
                            person, year, parameters
                        ):
                            added = annualized_ltss_unearned_source(
                                person, period, src, _exact_ann_64(src), _recover_cents
                            )
                            entered_total = entered_total + added
                        ann_u = where(entered_ssi, entered_total, ann_u)
            exact_e = where(use_ann_e, ann_e / 12.0, earned_64)
            exact_u = where(use_ann_u, ann_u / 12.0, unearned_64)
            earned_64 = exact_e
            unearned_64 = exact_u
            gross_total_64 = where(
                use_ann_e & use_ann_u,
                (ann_e + ann_u) / 12.0,
                exact_e + exact_u,
            )

        va_aa_64 = np.minimum(
            np.maximum(
                _recover_cents(
                    person("medicaid_ltss_va_aid_and_attendance_income", period)
                ),
                0.0,
            ),
            unearned_64,
        )
        fed_excl_64 = np.minimum(
            np.maximum(
                _recover_cents(person("medicaid_ltss_excluded_non_income", period)),
                0.0,
            ),
            np.maximum(unearned_64 - va_aa_64, 0.0),
        )
        countable_pre_trust = np.maximum(gross_total_64 - va_aa_64 - fed_excl_64, 0.0)
        raw_earned_dep_64 = np.maximum(
            _recover_cents(
                person("medicaid_ltss_earned_income_deposited_to_qit", period)
            ),
            0.0,
        )
        exempt_earned_dep_64 = np.maximum(
            _recover_cents(
                person("medicaid_ltss_exempt_earned_income_deposited_to_qit", period)
            ),
            0.0,
        )
        earned_dep_64 = np.minimum(
            np.maximum(raw_earned_dep_64 - exempt_earned_dep_64, 0.0),
            earned_64,
        )
        raw_unearned_dep_64 = np.maximum(
            _recover_cents(
                person("medicaid_ltss_unearned_income_deposited_to_qit", period)
            ),
            0.0,
        )
        exempt_unearned_dep_64 = np.maximum(
            _recover_cents(
                person("medicaid_ltss_exempt_unearned_income_deposited_to_qit", period)
            ),
            0.0,
        )
        countable_unearned_dep_64 = np.minimum(
            np.maximum(raw_unearned_dep_64 - exempt_unearned_dep_64, 0.0),
            np.maximum(unearned_64 - va_aa_64 - fed_excl_64, 0.0),
        )
        deposited_total = earned_dep_64 + countable_unearned_dep_64
        any_deposit = (raw_earned_dep_64 > 0.0) | (raw_unearned_dep_64 > 0.0)
        # OAC 317:35-5-41.6(a)(6)(B)(i): MIPT applies only when pre-trust
        # countable income is strictly ABOVE the categorically needy standard
        # (300% SSI FBR) and strictly LESS THAN the statewide average monthly
        # NF cost ($7,535 Jan-Jun 2026; $7,637 eff. July 1, 2026).
        not_above_sil = np.round(countable_pre_trust, 6) <= ok_sil
        at_or_above_ceiling = np.round(countable_pre_trust, 6) >= round(ceiling, 6)
        partial_deposit = np.round(deposited_total, 6) < np.round(
            countable_pre_trust, 6
        )
        return (
            (state == state.possible_values.OK)
            & any_deposit
            & (not_above_sil | at_or_above_ceiling | partial_deposit)
        )
