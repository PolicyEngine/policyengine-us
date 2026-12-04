from policyengine_us.model_api import *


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
        used_annual_earned = (
            (state != states.DE)
            & (person("medicaid_ltss_reported_gross_earned_income", period) == -1)
            & (not direct_earned_override)
        )
        used_annual_unearned = (
            (state != states.DE)
            & (person("medicaid_ltss_reported_gross_unearned_income", period) == -1)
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
                pretax = np.maximum(
                    _exact_annual_64("pre_tax_health_insurance_premiums"), 0.0
                )
                raw_e_sum = raw_e_sum - np.minimum(wages, pretax)
            ssi_e_overridden = _has_direct_input(
                "ssi_earned_income", year
            ) or not _is_unmodified_baseline("ssi_earned_income", year)
            if all_e_vars or ssi_e_overridden:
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
                (ssi_e_val if ssi_e_overridden else raw_e_sum) / float(MONTHS_IN_YEAR),
                0.0,
            )
            e_dep = np.minimum(
                np.maximum(
                    _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_earned_income_deposited_to_qit", period
                            ),
                            0,
                        )
                    )
                    - _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_exempt_earned_income_deposited_to_qit",
                                period,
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
            e_no_qit = (
                person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
                | person("or_medicaid_ltss_income_trust_invalid", period)
                | (
                    (
                        (state == states.TN)
                        | (
                            (state == states.MS)
                            & person(
                                "ms_medicaid_ltss_is_acute_care_only_hospital_stay",
                                period,
                            )
                        )
                    )
                    & person("medicaid_ltss_is_hospital_inpatient", period)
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
            unearned_sources = parameters(year).gov.ssa.ssi.income.sources.unearned
            raw_u_sum = np.zeros_like(own_unearned, dtype=np.float64)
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
            ssi_u_overridden = _has_direct_input(
                "ssi_unearned_income", year
            ) or not _is_unmodified_baseline("ssi_unearned_income", year)
            ssi_u_val = _recover_cents(person("ssi_unearned_income", year))
            g_u = np.maximum(
                (ssi_u_val if ssi_u_overridden else raw_u_sum) / float(MONTHS_IN_YEAR),
                0.0,
            )
            u_dep = np.minimum(
                np.maximum(
                    _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_unearned_income_deposited_to_qit", period
                            ),
                            0,
                        )
                    )
                    - _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_exempt_unearned_income_deposited_to_qit",
                                period,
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
            u_no_qit = (
                person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
                | person("co_medicaid_ltss_income_trust_invalid", period)
                | person("or_medicaid_ltss_income_trust_invalid", period)
                | (
                    (
                        (state == states.TN)
                        | (
                            (state == states.MS)
                            & person(
                                "ms_medicaid_ltss_is_acute_care_only_hospital_stay",
                                period,
                            )
                        )
                    )
                    & person("medicaid_ltss_is_hospital_inpatient", period)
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
