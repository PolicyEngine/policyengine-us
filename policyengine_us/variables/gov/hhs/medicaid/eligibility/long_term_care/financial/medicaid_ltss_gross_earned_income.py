from policyengine_us.model_api import *


class medicaid_ltss_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS gross monthly earned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own monthly work income before Medicaid LTSS income "
        "exclusions or qualified income trust deposits. Defaults to one "
        "twelfth of the existing gross SSI earned-income sources, which "
        "include wages and self-employment income without SSI exclusions "
        "or spousal deeming. A nonnegative "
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
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        reported = _recover_cents(
            person("medicaid_ltss_reported_gross_earned_income", period)
        )
        use_annual = reported == -1
        if not use_annual.any():
            return np.maximum(reported, 0.0)
        year = period.this_year
        state = person.household("state_code", period)
        states = state.possible_values
        batch3_nese_state = (
            (state == states.GA) | (state == states.IN) | (state == states.ID)
        )
        sources = parameters(year).gov.ssa.ssi.income.sources.earned
        p_payroll = parameters(year).gov.irs.payroll
        nese_factor = (
            1.0
            - float(p_payroll.social_security.rate.employer)
            - float(p_payroll.medicare.rate.employer)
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

        # Federal SSI methodology (42 USC 1382a(a)(1)(B), 42 USC 411,
        # 20 CFR 416.1111(b), POMS SI 00820.210, IDAPA 16.03.05.401.04;
        # elected by Indiana 405 IAC 2-1.1-5(a) overriding manual PM § 3410.15
        # — see us-in:medicaid-ltss-self-employment-loss-offset): net
        # self-employment losses offset wages, and for Batch 3 states
        # (GA, IN, ID) Schedule C, active Schedule F farm operations
        # (farm_operations_income), and K-1 Box 14 partnership self-employment
        # earnings (partnership_self_employment_net_earnings) are combined and
        # multiplied by the statutory 0.9235 NESE factor (1 - employer OASDI -
        # employer HI under 42 USC 411(a)(11) / IRC § 1402(a)(12)). Under
        # 42 USC 1382a(a)(1)(B) and 411(a)(11) (incorporated for GA/IN),
        # positive net earnings receive the 0.9235 deduction without the $400
        # taxable-income floor in § 411(b)(2) / POMS SI 00820.210. Under
        # IDAPA 16.03.05.401.04, Idaho disallows the deduction when no
        # self-employment Social Security (OASDI) tax is payable (adjusted
        # net earnings < $400 under 26 USC 1402(b)(2) or FICA-covered wages
        # at/above the OASDI wage base under 26 USC 1402(b)(1)).
        se_source_names = {
            "self_employment_income",
            "sstb_self_employment_income",
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        }
        se_tax_threshold = float(
            parameters(year).gov.irs.self_employment.net_earnings_exemption
        )
        ss_wage_base = float(parameters(year).gov.irs.payroll.social_security.cap)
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
        pretax_for_fica = np.maximum(
            _exact_annual_64("pre_tax_health_insurance_premiums"),
            0.0,
        )
        pretax_offset = np.minimum(wages_for_fica, pretax_for_fica)
        fica_deductions_64 = np.zeros_like(reported, dtype=np.float64)
        try:
            fica_contrib_sources = parameters(
                year
            ).gov.irs.gross_income.fica_pre_tax_contributions
            for f_src in fica_contrib_sources:
                if f_src in tbs_vars:
                    fica_deductions_64 = fica_deductions_64 + _exact_annual_64(f_src)
            covered_wages = np.maximum(wages_for_fica - fica_deductions_64, 0.0)
        except Exception:
            covered_wages = np.maximum(_exact_annual_64("payroll_tax_gross_wages"), 0.0)
        if "payroll_tax_gross_wages" in tbs_vars:
            payroll_wages_64 = np.maximum(
                _exact_annual_64("payroll_tax_gross_wages"), 0.0
            )
            # Honor direct overrides or reforms to payroll_tax_gross_wages /
            # fica_pre_tax_contributions per person while keeping float64
            # precision when unchanged so unrelated high-wage rows never taint
            # another person's OASDI wage-base test.
            wage_tol = np.maximum(
                0.05,
                2.0
                * np.spacing(np.abs(payroll_wages_64.astype(np.float32))).astype(
                    np.float64
                ),
            )
            covered_wages = np.where(
                np.abs(payroll_wages_64 - covered_wages) > wage_tol,
                payroll_wages_64,
                covered_wages,
            )
        apply_nese = np.where(
            state == states.ID,
            ((se_total * nese_factor) >= se_tax_threshold)
            & (covered_wages < ss_wage_base),
            se_total > 0.0,
        )
        nese_se_total = np.where(
            apply_nese,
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
        ssi_overridden = (
            earned_holder is not None
            and year in earned_holder.get_input_periods(branch_name=branch_name)
        ) or ssi_reformed
        # Always evaluate ssi_earned_income when all sources are variables so
        # PolicyEngine's dependency tracker invalidates cached results if a
        # named branch sets an explicit override after initial calculation.
        # Core's ssi_earned_income uses add(), which raises AttributeError when
        # a parameter path is placed in gov.ssa.ssi.income.sources.earned.
        if all_sources_are_vars or ssi_overridden:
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
        if ssi_overridden:
            annual_total = ssi_earned_value
        else:
            annual_total = selected_component_total
        annual_default = np.maximum(annual_total / float(MONTHS_IN_YEAR), 0.0)
        return where(use_annual, annual_default, np.maximum(reported, 0.0))
