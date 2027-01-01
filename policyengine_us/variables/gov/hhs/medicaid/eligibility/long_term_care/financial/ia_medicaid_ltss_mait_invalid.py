from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial._entered_ssi_unearned_income import (
    annualized_ltss_unearned_source,
    sources_added_to_entered_ssi_unearned_income,
)


class ia_medicaid_ltss_mait_invalid(Variable):
    value_type = bool
    entity = Person
    label = "Iowa Medical Assistance Income Trust fails strict 125% NF ceiling"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True for an Iowa institutional Medicaid LTSS applicant whose total "
        "pre-trust monthly countable income (including retained trust "
        "earnings under Iowa Code § 633C.1(12)) is at or above 125% of the "
        "statewide average monthly private-pay nursing facility cost "
        "($11,713.75 for Jan-Jun 2026; $12,002.50 for Jul-Dec 2026 per "
        "Iowa HHS Employees' Manual, Title 8, Chapter I, printed p. 46 / "
        "PDF p. 17) under Iowa Code "
        "§ 633C.3(1)-(2). Codified strict '<' in § 633C.3 governs over "
        "Iowa HHS webpage 'does not exceed' text (see conflict "
        "us-ia:medicaid-ltss-mait-ceiling-strict-vs-inclusive). When True, "
        "§ 633C.3(2)(b) requires all trust receipts to be paid out to the "
        "beneficiary and counted as income, disqualifying the MAIT deduction."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/633C.1.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf",
        "https://hhs.iowa.gov/media/18990/download#page=17",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=69",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820102",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        is_ia = state == state.possible_values.IA
        p_ia = parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.ia
        max_income = float(p_ia.income_trust.maximum_monthly_income)
        year = period.this_year
        branch_name = getattr(person.simulation, "branch_name", "default")
        tbs_vars = (
            person.simulation.tax_benefit_system.variables
            if getattr(person, "simulation", None) is not None
            else {}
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

            v_obj = tbs_vars.get(var_name)
            b_obj = _baseline_system.variables.get(var_name)
            if v_obj is None or b_obj is None:
                return False
            if getattr(v_obj, "is_neutralized", False) or getattr(
                v_obj, "is_deleted", False
            ):
                return False
            if v_obj.definition_period != target_period.unit:
                return False
            try:
                ab = parameters(target_period).gov.abolitions
                if var_name in ab and bool(ab[var_name]):
                    return False
            except Exception:
                pass
            v_fn = v_obj.get_formula(target_period)
            b_fn = b_obj.get_formula(target_period)
            return (
                getattr(v_obj, "adds", None) == getattr(b_obj, "adds", None)
                and getattr(v_obj, "subtracts", None)
                == getattr(b_obj, "subtracts", None)
                and getattr(v_obj, "defined_for", None)
                == getattr(b_obj, "defined_for", None)
                and getattr(v_obj, "default_value", None)
                == getattr(b_obj, "default_value", None)
                and (
                    v_fn is b_fn
                    or (
                        v_fn is not None
                        and b_fn is not None
                        and getattr(v_fn, "__code__", None)
                        == getattr(b_fn, "__code__", None)
                    )
                )
            )

        def _exact_annual_64(var_name):
            val = _recover_cents(person(var_name, year))
            if _has_direct_input(var_name, year) or not _is_unmodified_baseline(
                var_name, year
            ):
                return val
            var_obj = tbs_vars.get(var_name)
            adds_list = getattr(var_obj, "adds", None) if var_obj is not None else None
            if isinstance(adds_list, str):
                adds_list = person.simulation.tax_benefit_system.parameters.get_child(
                    adds_list
                )(year)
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
                        sub_ent = getattr(
                            getattr(tbs_vars[sub_name], "entity", None), "key", "person"
                        )
                        if sub_ent != "person":
                            tot = tot + _recover_cents(
                                person.simulation.calculate(
                                    sub_name, year, map_to="person"
                                )
                            )
                        else:
                            tot = tot + _exact_annual_64(sub_name)
                    else:
                        tot = tot + float(
                            person.simulation.tax_benefit_system.parameters.get_child(
                                sub_name
                            )(year)
                        )
                return tot
            return val

        gross_e = _recover_cents(
            max_(person("medicaid_ltss_gross_earned_income", period), 0)
        )
        gross_u = _recover_cents(
            max_(person("medicaid_ltss_gross_unearned_income", period), 0)
        )
        # Preserve exact float64 annual/12 sum when annual income inputs feed
        # the monthly screen so exact-ceiling combinations (e.g. $18,200 wages
        # + $125,830 pension = exact $12,002.50/mo) are not rounded below the
        # strict statutory ceiling by float32 division.
        used_annual_e = (
            is_ia
            & (person("medicaid_ltss_reported_gross_earned_income", period) == -1)
            & (person("medicaid_ltss_gross_earned_income_override", period) < 0)
            & (not _has_direct_input("medicaid_ltss_gross_earned_income", period))
            & _is_unmodified_baseline("medicaid_ltss_gross_earned_income", period)
        )
        used_annual_u = (
            is_ia
            & (person("medicaid_ltss_reported_gross_unearned_income", period) == -1)
            & (person("medicaid_ltss_gross_unearned_income_override", period) < 0)
            & (not _has_direct_input("medicaid_ltss_gross_unearned_income", period))
            & _is_unmodified_baseline("medicaid_ltss_gross_unearned_income", period)
        )

        if np.any(used_annual_e):
            if _has_direct_input(
                "ssi_earned_income", year
            ) or not _is_unmodified_baseline("ssi_earned_income", year):
                annual_e = _recover_cents(person("ssi_earned_income", year))
            else:
                earned_sources = parameters(year).gov.ssa.ssi.income.sources.earned
                annual_e = np.zeros_like(gross_e, dtype=np.float64)
                for src in earned_sources:
                    if src in tbs_vars:
                        annual_e = annual_e + _exact_annual_64(src)
                    else:
                        annual_e = annual_e + float(
                            person.simulation.tax_benefit_system.parameters.get_child(
                                src
                            )(year)
                        )
                if "employment_income" in earned_sources:
                    wages = np.maximum(_exact_annual_64("employment_income"), 0.0)
                    # Iowa counts income as SSI does (441 IAC 75.80(1)), and SSI
                    # leaves these amounts out of wages (POMS SI 00820.102;
                    # 42 U.S.C. 409(a)(2) and (15)). It is the list that
                    # medicaid_ltss_gross_earned_income subtracts.
                    pretax_sources = parameters(
                        year
                    ).gov.irs.gross_income.fica_pre_tax_contributions
                    pretax = np.zeros_like(gross_e, dtype=np.float64)
                    for src in pretax_sources:
                        if src in tbs_vars:
                            pretax = pretax + _exact_annual_64(src)
                    annual_e = annual_e - np.minimum(wages, np.maximum(pretax, 0.0))
            gross_e = where(
                used_annual_e,
                np.maximum(annual_e / float(MONTHS_IN_YEAR), 0.0),
                gross_e,
            )
        if np.any(used_annual_u):
            if not _is_unmodified_baseline("ssi_unearned_income", year):
                annual_u = _recover_cents(person("ssi_unearned_income", year))
            elif _has_direct_input("ssi_unearned_income", year):
                # An entered ssi_unearned_income leaves out the sources SSI
                # excludes, so they are added to it as they are summed by source.
                annual_u = _recover_cents(person("ssi_unearned_income", year))
                ssi_u_added_sources = sources_added_to_entered_ssi_unearned_income(
                    person, year, parameters
                )
                if ssi_u_added_sources:
                    annual_u = np.maximum(annual_u, 0.0)
                    for src in ssi_u_added_sources:
                        added = annualized_ltss_unearned_source(
                            person, period, src, _exact_annual_64(src), _recover_cents
                        )
                        annual_u = annual_u + added
            else:
                unearned_sources = ssi_gross_unearned_sources(parameters, year)
                annual_u = np.zeros_like(gross_u, dtype=np.float64)
                for src in unearned_sources:
                    if src in tbs_vars:
                        annual_u = annual_u + np.maximum(_exact_annual_64(src), 0.0)
                    else:
                        annual_u = annual_u + max(
                            float(
                                person.simulation.tax_benefit_system.parameters.get_child(
                                    src
                                )(year)
                            ),
                            0.0,
                        )
            gross_u = where(
                used_annual_u,
                np.maximum(annual_u / float(MONTHS_IN_YEAR), 0.0),
                gross_u,
            )

        va_aa = _recover_cents(
            max_(person("medicaid_ltss_va_aid_and_attendance_income", period), 0)
        )
        fed_non_inc = _recover_cents(
            max_(person("medicaid_ltss_excluded_non_income", period), 0)
        )
        # 42 U.S.C. § 1396b(f)(4)(C), 20 CFR § 416.1103(a)(1), (a)(5),
        # 441 IAC 75.80(1), & SSA POMS SI 00815.050 D.2.c.1 (ruling over Iowa
        # HHS Manual Title 8 Ch. I p. 23 & Ch. E pp. 30, 44): exclude only
        # qualifying medical reimbursements/restricted prospective medical
        # payments already included in the active monthly gross unearned income
        # source (capped by reported LTCI); flat-rate per-diem LTCI paid
        # without regard to actual charges remains countable.
        ltci_reimb_raw = _recover_cents(
            max_(person("ia_medicaid_ltss_qualifying_ltci_reimbursements", period), 0)
        )
        ltci_gross_raw = _recover_cents(
            max_(person("medicaid_ltss_long_term_care_insurance_income", period), 0)
        )
        ia_gross_u_h = (
            person.get_holder("medicaid_ltss_gross_unearned_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        ia_direct_gross_u = ia_gross_u_h is not None and period in set(
            ia_gross_u_h.get_input_periods(
                branch_name=getattr(person.simulation, "branch_name", "default")
            )
        )
        ia_gross_u_reformed = not _is_unmodified_baseline(
            "medicaid_ltss_gross_unearned_income", period
        )
        ia_has_monthly_unearned = ia_direct_gross_u | (
            (not ia_gross_u_reformed)
            & (
                (person("medicaid_ltss_gross_unearned_income_override", period) >= 0)
                | (person("medicaid_ltss_reported_gross_unearned_income", period) >= 0)
            )
        )
        ltci_reimb = where(
            ia_has_monthly_unearned,
            np.minimum(ltci_reimb_raw, ltci_gross_raw),
            0.0,
        )
        retained_trust_earnings = _recover_cents(
            max_(person("ia_medicaid_ltss_mait_retained_trust_earnings", period), 0)
        )
        direct_medical_earnings = _recover_cents(
            max_(
                person("ia_medicaid_ltss_mait_direct_medical_earnings", period),
                0,
            )
        )
        distributed_current_earnings = _recover_cents(
            max_(
                person(
                    "ia_medicaid_ltss_mait_current_month_distributed_earnings", period
                ),
                0,
            )
        )
        pre_trust_countable = (
            np.maximum(gross_e + gross_u - va_aa - fed_non_inc - ltci_reimb, 0.0)
            + retained_trust_earnings
            + direct_medical_earnings
            + distributed_current_earnings
        )
        return is_ia & (np.round(pre_trust_countable, 6) >= np.round(max_income, 6))
