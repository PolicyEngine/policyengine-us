from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)
from policyengine_us.tools.ltss_mn_inputs import (
    ltss_is_hospital_inpatient_at,
    ltss_setting_at,
)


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
        "Georgia, Indiana, Idaho, Arizona, Tennessee, and New Mexico. In "
        "Idaho, because 42 USC 1396r-5(b)(2) governs post-eligibility "
        "income attribution, a married institutional applicant budgeted "
        "as an individual (whether with a community spouse or a spouse "
        "institutionalized elsewhere) may use the community-property "
        "method under IDAPA 16.03.05.761 and .763-.766 when an over-cap "
        "spouse elects it with spouse community income explicitly supplied "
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
        "SSI method and precludes CP budgeting. Arizona "
        "(§ 1115 ALTCS demonstration; A.A.C. R9-28-408(B)(1) and "
        "R9-28-410(C)(3); A.R.S. § 36-2934.01(D)) excludes interest and "
        "dividends (medicaid_ltss_interest_income and "
        "medicaid_ltss_dividend_income per AHCCCS Policy 606.KK) and VA "
        "Aid and Attendance/Housebound payments, adds countable "
        "Income-Only Trust disbursements paid to the beneficiary or for "
        "food/shelter "
        "(az_medicaid_ltss_income_only_trust_countable_distributions), "
        "and for applicants with a community spouse and explicitly "
        "supplied spouse income evaluates the half-combined community-"
        "property gross budget first and falls back to name-on-the-check "
        "attribution only if half-combined exceeds 300% FBR (AHCCCS EPM "
        "Example E610B). Tennessee (42 USC 1396b(f)(4)(C), 20 CFR "
        "416.1123(b)(2), approved SPA TN-25-0007 pp. 44-45 (superseding "
        "TN-21-0010 effective July 1, 2025), and Tenn. Comp. "
        "R. & Regs. 1200-13-20-.06(3)(b)61.(i)) follows federal gross-"
        "income methodology without SSI disregards, countable-resource "
        "investment exclusions, or tax-withholding deductions above the "
        "300% gross cap, while excluding VA Aid and Attendance/Housebound "
        "allowances. "
        "New Mexico (N.M. Admin. Code § 8.281.500.17(E), .19(B)(4); "
        "Approved State Plan Supplement 8a pp. 152, 176) excludes VA Aid "
        "and Attendance payments before pooling, splits actual married "
        "pre-QIT community income (earned and unearned, excluding "
        "substantiated applicant separate income in "
        "medicaid_ltss_applicant_separate_income and separate spouse "
        "income) 50/50 when spouse community income is explicitly "
        "supplied (>= 0) before deducting valid Income Diversion Trust "
        "deposits whenever lower than name-on-the-check attribution, and "
        "tests the post-attribution gross total against the 300% SSI FFP "
        "ceiling without section 1382a(b) disregards per 42 USC "
        "1396b(f)(4)(C), 42 CFR 435.1005, and Supplement 8a. "
        "South Dakota (S.D. Admin. R. 67:46:04:03(6)(a),(b),(e) and "
        "67:46:04:14), Alaska (Alaska Stat. § 47.07.020(b)(6); 7 AAC "
        "100.502(a)(4)), and Mississippi (23 Miss. Admin. Code Pt. 105, "
        "R. 7.4) follow federal 42 USC 1396b(f)(4)(C) without SSI "
        "disregards or state-level irregular-income/rounding overrides "
        "above the 300% gross cap, excluding VA Aid and Attendance / "
        "unreimbursed medical expense payments "
        "(medicaid_ltss_va_aid_and_attendance_income) and federally "
        "excluded Nazi persecution payments, reduced $90 VA nursing-"
        "facility pensions, VA Ch. 18 allowances, and ANCSA Settlement "
        "Trust distributions (medicaid_ltss_excluded_non_income), and "
        "adding back countable QIT / Miller Trust distributions reported "
        "in medicaid_ltss_qit_countable_distributions in South Dakota "
        "(S.D. Admin. R. 67:46:05:33.01) and Alaska (7 AAC 100.606(c))."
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
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-408",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_600_Income_Eligibility/606_Types_of_Income/KK_Interest_and_Dividends.htm",
        "https://epm.azahcccs.gov/epmplus/Examples/E803_Special_Treatment_Trust_Examples/A_STTs_and_Income_Calculations.htm",
        "https://epm.azahcccs.gov/epmplus/Examples/E610_Examples_for_Calculating_Income_Eligibility_for_ALTCS/B_Gross_Income_Test_Calculation_-_Community_Spouse.htm",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.06",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.hsd.state.nm.us/wp-content/uploads/State-Plan-Pages-searchable-031121.pdf#page=176",
        "https://www.law.cornell.edu/regulations/south-dakota/ARSD-67-46-04-03",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:14",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.502",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=26",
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

    def _recover_cents_az(values):
        arr32 = np.asarray(values, dtype=np.float32)
        arr64 = arr32.astype(np.float64)
        rounded = np.round(arr64, 2)
        unique_cent = (
            (rounded.astype(np.float32) == arr32)
            & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
            & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
        )
        return np.where(unique_cent, rounded, arr64)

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
        input_periods = holder.get_input_periods(branch_name=branch_name)
        return target_period in input_periods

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
        if var_end != base_end:
            period_start = str(target_period.start)
            var_ended = var_end is not None and str(var_end) < period_start
            base_ended = base_end is not None and str(base_end) < period_start
            if var_ended != base_ended:
                return False
        if getattr(var_obj, "definition_period", None) != getattr(
            base_obj, "definition_period", None
        ):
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

    def _exact_annual_64(var_name, recover_fn=_recover_cents):
        # Always evaluate the requested variable so dependency tracking
        # stays intact for branch cache invalidation, while summing
        # additive composite variables (e.g. pension_income, interest_income,
        # tax_unit_rental_income) from their leaf components in float64 ONLY
        # when Core is actively using its unmodified additive baseline
        # definition (not directly overridden, not neutralized, and not
        # replaced by a reform).
        var_obj = tbs_vars.get(var_name)
        ent_key = (
            getattr(getattr(var_obj, "entity", None), "key", None)
            if var_obj is not None
            else None
        )
        if ent_key is not None and ent_key != "person":
            entity_pop = getattr(person, ent_key, None)
            if entity_pop is None:
                raise ValueError(f"Unsupported entity {ent_key} for {var_name}")
            val = recover_fn(entity_pop(var_name, year))
            ent_holder = (
                entity_pop.get_holder(var_name)
                if getattr(person, "simulation", None) is not None
                else None
            )
            ent_direct = (
                ent_holder is not None
                and year in ent_holder.get_input_periods(branch_name=branch_name)
            )
            if ent_direct or not _is_unmodified_baseline(var_name, year):
                return val
            adds_list = getattr(var_obj, "adds", None)
            if (
                var_obj.get_formula(year) is None
                and adds_list
                and isinstance(adds_list, (list, tuple))
                and not getattr(var_obj, "subtracts", None)
                and all(
                    (sub_name not in tbs_vars)
                    or getattr(getattr(tbs_vars[sub_name], "entity", None), "key", None)
                    in ("person", ent_key)
                    for sub_name in adds_list
                )
            ):
                tot = np.zeros_like(val, dtype=np.float64)
                for sub_name in adds_list:
                    if sub_name in tbs_vars:
                        sub_ent = getattr(
                            getattr(tbs_vars[sub_name], "entity", None), "key", None
                        )
                        if sub_ent == "person":
                            tot = tot + entity_pop.sum(
                                _exact_annual_64(sub_name, recover_fn=recover_fn)
                            )
                        else:
                            tot = tot + _exact_annual_64(
                                sub_name, recover_fn=recover_fn
                            )
                    else:
                        tot = tot + float(
                            person.simulation.tax_benefit_system.parameters.get_child(
                                sub_name
                            )(year)
                        )
                return tot
            return val
        if (
            var_name == "social_security_disability"
            and getattr(person, "simulation", None) is not None
        ):
            from policyengine_us.tools.ltss_mn_inputs import (
                resolve_ssdi_monthly_amount64,
            )

            return resolve_ssdi_monthly_amount64(
                person, period, branch_name=branch_name
            ) * float(MONTHS_IN_YEAR)
        val = recover_fn(person(var_name, year))
        if _has_direct_input(var_name, year) or not _is_unmodified_baseline(
            var_name, year
        ):
            return val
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
                    tot = tot + _exact_annual_64(sub_name, recover_fn=recover_fn)
                else:
                    tot = tot + float(
                        person.simulation.tax_benefit_system.parameters.get_child(
                            sub_name
                        )(year)
                    )
            return tot
        return val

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
        or not _is_unmodified_baseline("medicaid_ltss_gross_unearned_income", period)
        or not _is_unmodified_baseline(
            "medicaid_ltss_qit_adjusted_unearned_income", period
        )
    )
    _int_h_b4 = (
        person.get_holder("medicaid_ltss_interest_income")
        if getattr(person, "simulation", None) is not None
        else None
    )
    _div_h_b4 = (
        person.get_holder("medicaid_ltss_dividend_income")
        if getattr(person, "simulation", None) is not None
        else None
    )
    _int_unmod = _is_unmodified_baseline("medicaid_ltss_interest_income", period)
    _div_unmod = _is_unmodified_baseline("medicaid_ltss_dividend_income", period)
    if (not _has_direct_input("medicaid_ltss_interest_income", period)) and (
        not _int_unmod
    ):
        person("medicaid_ltss_interest_income", period)
    if (not _has_direct_input("medicaid_ltss_dividend_income", period)) and (
        not _div_unmod
    ):
        person("medicaid_ltss_dividend_income", period)
    direct_interest_override = _has_direct_input(
        "medicaid_ltss_interest_income", period
    ) or (
        not _int_unmod
        and not _ltss_formula_returned_none(
            getattr(person, "simulation", None), _int_h_b4, period
        )
    )
    direct_dividend_override = _has_direct_input(
        "medicaid_ltss_dividend_income", period
    ) or (
        not _div_unmod
        and not _ltss_formula_returned_none(
            getattr(person, "simulation", None), _div_h_b4, period
        )
    )

    def _b4_month_scoped_reported(var_name, raw_values):
        sim = getattr(person, "simulation", None)
        holder = person.get_holder(var_name) if sim is not None else None
        if sim is not None:
            v_obj = sim.tax_benefit_system.variables.get(var_name)
            if v_obj is not None and (
                (
                    v_obj.get_formula(period) is not None
                    and not _ltss_formula_returned_none(sim, holder, period)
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
        input_periods = (
            holder.get_input_periods(branch_name=branch_name)
            if holder is not None
            else ()
        )
        if period in input_periods or period.this_year in input_periods:
            return raw_values
        b4_mask = (state == states.AZ) | (state == states.TN) | (state == states.NM)
        return where(
            b4_mask, np.full_like(raw_values, -1.0, dtype=np.float64), raw_values
        )

    reported_earned_eff = _b4_month_scoped_reported(
        "medicaid_ltss_reported_gross_earned_income",
        person("medicaid_ltss_reported_gross_earned_income", period),
    )
    reported_unearned_eff = _b4_month_scoped_reported(
        "medicaid_ltss_reported_gross_unearned_income",
        person("medicaid_ltss_reported_gross_unearned_income", period),
    )
    used_annual_earned = (
        (reported_earned_eff == -1)
        & (person("medicaid_ltss_gross_earned_income_override", period) < 0)
        & (not direct_earned_override)
    )
    used_annual_unearned = (
        (reported_unearned_eff == -1)
        & (person("medicaid_ltss_gross_unearned_income_override", period) < 0)
        & (not direct_unearned_override)
    )

    ssi_u_obj = tbs_vars.get("ssi_unearned_income")

    def _wrapper_direct_input_months(var_name, entity_key, src_obj):
        sim = getattr(person, "simulation", None)
        if sim is None:
            return np.zeros(12, dtype=bool)
        pop = sim.populations.get(entity_key)
        if pop is None:
            return np.zeros(12, dtype=bool)
        holder = pop.get_holder(var_name)
        if holder is None:
            return np.zeros(12, dtype=bool)
        in_periods = set(holder.get_input_periods(branch_name=branch_name))
        if year in in_periods:
            return np.ones(12, dtype=bool)
        from policyengine_core.periods import period as pe_period

        yr_num = year.start.year
        direct_m = np.zeros(12, dtype=bool)
        for m in range(1, 13):
            if pe_period(f"{yr_num}-{m:02d}") in in_periods:
                direct_m[m - 1] = True
        return direct_m

    ssi_u_direct_months = _wrapper_direct_input_months(
        "ssi_unearned_income", "person", ssi_u_obj
    )
    ssi_u_formula_ov_months = np.zeros(12, dtype=bool)
    if ssi_u_obj is not None and getattr(ssi_u_obj, "definition_period", None) == MONTH:
        from policyengine_core.periods import period as pe_period

        yr_num = year.start.year
        for m in range(1, 13):
            if ssi_u_obj.get_formula(pe_period(f"{yr_num}-{m:02d}")) is not None:
                ssi_u_formula_ov_months[m - 1] = True
    ssi_u_opaque_months = ssi_u_direct_months | ssi_u_formula_ov_months
    ssi_u_direct_any = False
    if np.any(ssi_u_opaque_months):
        ssi_u_direct_any = True
    ssi_u_direct_all = False
    if np.all(ssi_u_opaque_months):
        ssi_u_direct_all = True
    ssi_u_base_unmodified = _is_unmodified_baseline("ssi_unearned_income", year)
    n_people_az = len(np.asarray(state))
    ssi_u_direct_row_mask = np.zeros(n_people_az, dtype=bool)
    ssi_u_partial_year_direct = False
    if (
        ssi_u_base_unmodified
        and _has_direct_input("ssi_unearned_income", year)
        and getattr(person, "simulation", None) is not None
    ):
        _sim_az = person.simulation
        _h_az = person.get_holder("ssi_unearned_income")
        _arr_az = (
            _h_az.get_array(year, branch_name=branch_name)
            if _h_az is not None
            else None
        )
        _arr_az_np = (
            np.asarray(_arr_az, dtype=np.float64)
            if _arr_az is not None
            else np.zeros(n_people_az, dtype=np.float64)
        )
        _anc_az = []
        _cur_az = _sim_az
        while _cur_az is not None:
            _b_az = getattr(_cur_az, "branch_name", "default")
            if _b_az not in _anc_az:
                _anc_az.append(_b_az)
            _cur_az = getattr(_cur_az, "parent_branch", None)
        _all_rows_az = any(
            _b_az != "default"
            and _h_az is not None
            and _h_az._get_array_from_storage(year, _b_az) is not None
            for _b_az in _anc_az
        )
        _rec_set_az = getattr(_h_az, "_ltss_set_inputs", None) if _h_az else None
        if not _all_rows_az and _rec_set_az:
            _all_rows_az = any((_b_az, year) in _rec_set_az for _b_az in _anc_az)
        if _all_rows_az:
            ssi_u_direct_row_mask = np.ones(n_people_az, dtype=bool)
        else:
            _sit_az = (
                _sim_az.situation_input.get("people", {})
                if isinstance(getattr(_sim_az, "situation_input", None), dict)
                else {}
            )
            _pids_az = list(getattr(person, "ids", ()))
            if len(_pids_az) == n_people_az and _sit_az:
                from policyengine_core import periods as _pe_p_az

                _raw_def_az = getattr(_sim_az, "default_input_period", None)
                _def_p_az = None
                if _raw_def_az is not None:
                    try:
                        _def_p_az = _pe_p_az.period(str(_raw_def_az))
                    except Exception:
                        _def_p_az = None
                _bk_az = list(_sit_az.keys())
                _nb_az = len(_bk_az)
                _ax_az = (
                    _nb_az > 0
                    and n_people_az >= _nb_az
                    and n_people_az % _nb_az == 0
                    and all(
                        _pids_az[i] == f"{_bk_az[i % _nb_az]}{i // _nb_az}"
                        for i in range(n_people_az)
                    )
                )
                _m_az = np.zeros(n_people_az, dtype=bool)
                _any_az = False
                for _i_az, _pid_az in enumerate(_pids_az):
                    _opid_az = _bk_az[_i_az % _nb_az] if _ax_az else _pid_az
                    _pd_az = _sit_az.get(_opid_az)
                    if (
                        not isinstance(_pd_az, dict)
                        or "ssi_unearned_income" not in _pd_az
                    ):
                        continue
                    _vin_az = _pd_az.get("ssi_unearned_income")
                    if _vin_az is None:
                        continue
                    if isinstance(_vin_az, dict):
                        for _k_az, _v_az in _vin_az.items():
                            if _v_az is None:
                                continue
                            try:
                                _pk_az = _pe_p_az.period(str(_k_az))
                            except Exception:
                                continue
                            if _pk_az == year or (
                                _pk_az.unit == YEAR
                                and _pk_az.start.year == year.start.year
                            ):
                                _m_az[_i_az] = True
                                _any_az = True
                                break
                    elif _def_p_az is not None and (
                        _def_p_az == year
                        or (
                            _def_p_az.unit == YEAR
                            and _def_p_az.start.year == year.start.year
                        )
                    ):
                        _m_az[_i_az] = True
                        _any_az = True
                if _ax_az:
                    _axes_az = _sim_az.situation_input.get("axes")
                    if isinstance(_axes_az, (list, tuple)):
                        for _grp_az in _axes_az:
                            if not isinstance(_grp_az, (list, tuple)):
                                continue
                            for _ax_item in _grp_az:
                                if (
                                    isinstance(_ax_item, dict)
                                    and _ax_item.get("name") == "ssi_unearned_income"
                                ):
                                    try:
                                        _ap_az = _pe_p_az.period(
                                            str(_ax_item.get("period") or _raw_def_az)
                                        )
                                    except Exception:
                                        _ap_az = None
                                    if _ap_az is not None and (
                                        _ap_az == year
                                        or (
                                            _ap_az.unit == YEAR
                                            and _ap_az.start.year == year.start.year
                                        )
                                    ):
                                        _ai_az = int(_ax_item.get("index", 0))
                                        if 0 <= _ai_az < _nb_az:
                                            _m_az[_ai_az::_nb_az] = True
                                            _any_az = True
                if _any_az:
                    _om_az = ~_m_az
                    _dv_az = _h_az.variable.default_value if _h_az is not None else 0.0
                    if np.any(_om_az) and np.any(_arr_az_np[_om_az] != _dv_az):
                        ssi_u_direct_row_mask = np.ones(n_people_az, dtype=bool)
                    else:
                        ssi_u_direct_row_mask = _m_az
                else:
                    ssi_u_direct_row_mask = np.ones(n_people_az, dtype=bool)
            else:
                _arr_az_f32 = (
                    np.asarray(_arr_az, dtype=np.float32)
                    if _arr_az is not None
                    else np.zeros(n_people_az, dtype=np.float32)
                )
                ssi_u_direct_row_mask = (_arr_az_f32 != 0.0) | (
                    ~np.signbit(_arr_az_f32)
                )
        if not np.all(ssi_u_direct_row_mask):
            ssi_u_partial_year_direct = True
            ssi_u_opaque_months = np.zeros(12, dtype=bool)
            ssi_u_direct_any = False
            ssi_u_direct_all = False
    ssi_u_overridden = ssi_u_direct_all or not ssi_u_base_unmodified
    # If a Reform overrides ssi_unearned_income solely via an explicit
    # `adds` list (without a custom formula, abolition, neutralization, or
    # full-year direct input), inspect that active `adds` list so Arizona still
    # excludes interest/dividends explicitly included in the reformed
    # unearned base in formula-derived months while suppressing exclusion in
    # any directly overridden months.
    ssi_u_abolished = False
    try:
        if (
            ssi_u_obj is not None
            and getattr(ssi_u_obj, "definition_period", None) == MONTH
        ):
            from policyengine_core.periods import period as pe_period

            yr_num = year.start.year
            all_ab = True
            for m in range(1, 13):
                _ab_m = parameters(pe_period(f"{yr_num}-{m:02d}")).gov.abolitions
                if not (
                    "ssi_unearned_income" in _ab_m
                    and bool(_ab_m["ssi_unearned_income"])
                ):
                    all_ab = False
                    break
            ssi_u_abolished = all_ab
        else:
            _ab = parameters(year).gov.abolitions
            ssi_u_abolished = "ssi_unearned_income" in _ab and bool(
                _ab["ssi_unearned_income"]
            )
    except Exception:
        pass
    ssi_u_end = getattr(ssi_u_obj, "end", None) if ssi_u_obj is not None else None
    ssi_u_ended = ssi_u_end is not None and str(ssi_u_end) < str(year.start)

    def _resolve_adds_by_month(raw_adds, is_monthly):
        if isinstance(raw_adds, (list, tuple)):
            lst = list(raw_adds)
            return [lst] * 12, lst
        if (
            isinstance(raw_adds, str)
            and getattr(person, "simulation", None) is not None
        ):
            try:
                p_node = person.simulation.tax_benefit_system.parameters.get_child(
                    raw_adds
                )
                if is_monthly:
                    from policyengine_core.periods import period as pe_period

                    yr_num = year.start.year
                    per_m = []
                    union_l = []
                    seen = set()
                    for m in range(1, 13):
                        _pv = p_node(pe_period(f"{yr_num}-{m:02d}"))
                        m_list = list(_pv) if isinstance(_pv, (list, tuple)) else []
                        per_m.append(m_list)
                        for s_item in m_list:
                            if s_item not in seen:
                                seen.add(s_item)
                                union_l.append(s_item)
                    return per_m, union_l
                _pv = p_node(year)
                if isinstance(_pv, (list, tuple)):
                    lst = list(_pv)
                    return [lst] * 12, lst
            except Exception:
                return None, None
        return None, None

    def _wrapper_formula_months(src_obj):
        if getattr(src_obj, "definition_period", None) == MONTH:
            from policyengine_core.periods import period as pe_period

            yr_num = year.start.year
            return np.array(
                [
                    src_obj.get_formula(pe_period(f"{yr_num}-{m:02d}")) is not None
                    for m in range(1, 13)
                ],
                dtype=bool,
            )
        has_f = src_obj.get_formula(year) is not None
        return np.full(12, has_f, dtype=bool)

    raw_ssi_u_adds = getattr(ssi_u_obj, "adds", None) if ssi_u_obj is not None else None
    ssi_u_is_monthly_def = (
        ssi_u_obj is not None and getattr(ssi_u_obj, "definition_period", None) == MONTH
    )
    resolved_ssi_u_adds_per_m = None
    resolved_ssi_u_adds = None
    if isinstance(raw_ssi_u_adds, (list, tuple)) or (
        isinstance(raw_ssi_u_adds, str) and ssi_u_overridden
    ):
        resolved_ssi_u_adds_per_m, resolved_ssi_u_adds = _resolve_adds_by_month(
            raw_ssi_u_adds, ssi_u_is_monthly_def
        )
    ssi_u_all_formula_ov = False
    if np.all(ssi_u_formula_ov_months):
        ssi_u_all_formula_ov = True
    ssi_u_reformed_adds = (
        ssi_u_overridden
        and not ssi_u_direct_all
        and ssi_u_obj is not None
        and not getattr(ssi_u_obj, "is_neutralized", False)
        and not getattr(ssi_u_obj, "is_deleted", False)
        and not ssi_u_abolished
        and not ssi_u_ended
        and (
            ssi_u_obj.get_formula(year) is None
            or (
                getattr(ssi_u_obj, "definition_period", None) == MONTH
                and not ssi_u_all_formula_ov
            )
        )
        and resolved_ssi_u_adds is not None
        and not getattr(ssi_u_obj, "subtracts", None)
    )
    ssi_u_opaque = ssi_u_overridden and not ssi_u_reformed_adds
    ssi_u_opaque_row = ssi_u_opaque | (
        ssi_u_partial_year_direct & ssi_u_direct_row_mask
    )
    need_unearned_sources = False
    if not ssi_u_reformed_adds and not ssi_u_opaque and np.any(used_annual_unearned):
        need_unearned_sources = True
    unearned_sources_list = (
        parameters(year).gov.ssa.ssi.income.sources.unearned
        if need_unearned_sources
        else ()
    )
    effective_unearned_sources = (
        resolved_ssi_u_adds if ssi_u_reformed_adds else unearned_sources_list
    )
    # Map each reachable interest/dividend leaf to a list of (agg_entity, active_mask)
    # paths so overridden, abolished, expired, or defined_for-false wrappers stop
    # recursion and group-entity wrappers (e.g., tax_unit) sum across the group.
    n_people = len(np.asarray(state))
    expanded_source_paths = {}

    def _wrapper_is_inactive(src_name, src_obj):
        if getattr(src_obj, "is_neutralized", False) or getattr(
            src_obj, "is_deleted", False
        ):
            return True
        if getattr(src_obj, "definition_period", None) == MONTH:
            return False
        src_end = getattr(src_obj, "end", None)
        if src_end is not None and str(src_end) < str(year.start):
            return True
        try:
            abolitions = parameters(year).gov.abolitions
            if src_name in abolitions and bool(abolitions[src_name]):
                return True
        except Exception:
            pass
        return False

    def _eval_defined_for_mask(df_name, target_entity_key, eval_period):
        # Match PolicyEngine Core's exact defined_for semantics: evaluate
        # simulation.calculate(df_name, eval_period, map_to=target_entity_key) > 0
        # so negative numeric values (e.g. -$1) evaluate False and group
        # entities aggregate person-level flags identically to Core.
        raw_mapped = person.simulation.calculate(
            df_name, eval_period, map_to=target_entity_key
        )
        mask_on_target = np.asarray(raw_mapped, dtype=np.float64) > 0
        if target_entity_key == "person":
            return mask_on_target
        return np.asarray(
            getattr(person, target_entity_key).project(mask_on_target), dtype=bool
        )

    def _wrapper_active_months(src_obj, src_entity_key):
        src_name_w = getattr(src_obj, "name", None)
        src_df = getattr(src_obj, "defined_for", None)
        src_end = getattr(src_obj, "end", None)
        if getattr(src_obj, "definition_period", None) == MONTH:
            # A monthly reform wrapper summed into annual ssi_unearned_income
            # contributes only for the exact set of months of `year` in which
            # it is active (checking end date, monthly abolitions, and
            # defined_for per month); nested monthly wrappers intersect their
            # month sets.
            from policyengine_core.periods import period as pe_period

            has_abol_node = False
            if src_name_w is not None:
                try:
                    _sim_p = (
                        person.simulation.tax_benefit_system.parameters
                        if getattr(person, "simulation", None) is not None
                        else None
                    )
                    if _sim_p is not None and hasattr(_sim_p.gov, "abolitions"):
                        has_abol_node = src_name_w in getattr(
                            _sim_p.gov.abolitions, "children", {}
                        )
                    if not has_abol_node:
                        has_abol_node = src_name_w in parameters(year).gov.abolitions
                except Exception:
                    has_abol_node = False
            if src_df is None and src_end is None and not has_abol_node:
                return np.ones((12, n_people), dtype=bool)
            month_mask = np.zeros((12, n_people), dtype=bool)
            yr_num = year.start.year
            for m in range(1, 13):
                m_period = pe_period(f"{yr_num}-{m:02d}")
                if src_end is not None and str(src_end) < str(m_period.start):
                    continue
                if has_abol_node:
                    try:
                        if bool(parameters(m_period).gov.abolitions[src_name_w]):
                            continue
                    except Exception:
                        pass
                if src_df is not None:
                    month_mask[m - 1] = _eval_defined_for_mask(
                        src_df, src_entity_key, m_period
                    )
                else:
                    month_mask[m - 1] = True
            return month_mask
        if src_df is not None:
            yr_mask = _eval_defined_for_mask(src_df, src_entity_key, year)
            return np.broadcast_to(yr_mask[None, :], (12, n_people)).copy()
        return np.ones((12, n_people), dtype=bool)

    az_excluded_leaf_targets = frozenset(
        (
            "interest_income",
            "taxable_interest_income",
            "tax_exempt_interest_income",
            "dividend_income",
            "ordinary_dividend_income",
            "qualified_dividend_income",
            "non_qualified_dividend_income",
        )
    )

    def _collect_nested_adds(source_list, path_stack, chain):
        for src in source_list:
            if src in path_stack:
                continue
            src_obj = tbs_vars.get(src)
            if src_obj is None:
                continue
            if _wrapper_is_inactive(src, src_obj):
                continue
            src_entity_key = getattr(getattr(src_obj, "entity", None), "key", "person")
            step_months = _wrapper_active_months(src_obj, src_entity_key)
            direct_months = _wrapper_direct_input_months(src, src_entity_key, src_obj)
            dm_2d = (
                direct_months[:, None] if np.ndim(direct_months) == 1 else direct_months
            )
            eff_months = step_months | dm_2d
            if not np.any(eff_months):
                continue
            next_chain = chain + ((src_entity_key, eff_months),)
            if src in az_excluded_leaf_targets:
                expanded_source_paths.setdefault(src, []).append(next_chain)
                # Stop at the highest excluded target on this path so
                # independent aggregate and leaf paths in different months
                # remain cleanly additive without double-counting descendants.
                continue
            formula_m = _wrapper_formula_months(src_obj)
            if not getattr(src_obj, "subtracts", None):
                recurse_months = step_months & (~dm_2d) & (~formula_m[:, None])
                if not np.any(recurse_months):
                    continue
                raw_sub = getattr(src_obj, "adds", None)
                src_is_m = getattr(src_obj, "definition_period", None) == MONTH
                sub_per_m, sub_union = _resolve_adds_by_month(raw_sub, src_is_m)
                if sub_union:
                    for sub_name in dict.fromkeys(sub_union):
                        sub_counts_m = [sub_per_m[m].count(sub_name) for m in range(12)]
                        for occ_i in range(max(sub_counts_m, default=0)):
                            sub_present = np.array(
                                [sub_counts_m[m] > occ_i for m in range(12)],
                                dtype=bool,
                            )[:, None]
                            sub_rm = recurse_months & sub_present
                            if np.any(sub_rm):
                                _collect_nested_adds(
                                    [sub_name],
                                    path_stack | {src},
                                    chain + ((src_entity_key, sub_rm),),
                                )

    ssi_u_root_months = (
        _wrapper_active_months(ssi_u_obj, "person")
        if ssi_u_reformed_adds
        else np.ones((12, n_people), dtype=bool)
    ) & (~ssi_u_opaque_months[:, None])
    if ssi_u_reformed_adds and resolved_ssi_u_adds_per_m is not None:
        for top_src in dict.fromkeys(effective_unearned_sources):
            top_counts_m = [
                resolved_ssi_u_adds_per_m[m].count(top_src) for m in range(12)
            ]
            for occ_i in range(max(top_counts_m, default=0)):
                top_present = np.array(
                    [top_counts_m[m] > occ_i for m in range(12)],
                    dtype=bool,
                )[:, None]
                top_rm = ssi_u_root_months & top_present
                if np.any(top_rm):
                    _collect_nested_adds(
                        [top_src],
                        frozenset(),
                        (("person", top_rm),),
                    )
    else:
        _collect_nested_adds(
            effective_unearned_sources,
            frozenset(),
            (("person", ssi_u_root_months),),
        )
    interest_in_ssi_sources = any(
        s in expanded_source_paths
        for s in (
            "interest_income",
            "taxable_interest_income",
            "tax_exempt_interest_income",
        )
    )
    dividend_in_ssi_sources = any(
        s in expanded_source_paths
        for s in (
            "dividend_income",
            "ordinary_dividend_income",
            "qualified_dividend_income",
            "non_qualified_dividend_income",
        )
    )
    reported_interest_eff = _b4_month_scoped_reported(
        "medicaid_ltss_reported_interest_income",
        person("medicaid_ltss_reported_interest_income", period),
    )
    reported_dividend_eff = _b4_month_scoped_reported(
        "medicaid_ltss_reported_dividend_income",
        person("medicaid_ltss_reported_dividend_income", period),
    )
    used_annual_interest = (
        (reported_interest_eff == -1)
        & (reported_unearned_eff == -1)
        & (person("medicaid_ltss_gross_unearned_income_override", period) < 0)
        & (not direct_interest_override)
        & (not direct_unearned_override)
        & (~ssi_u_opaque_row)
    )
    used_annual_dividend = (
        (reported_dividend_eff == -1)
        & (reported_unearned_eff == -1)
        & (person("medicaid_ltss_gross_unearned_income_override", period) < 0)
        & (not direct_dividend_override)
        & (not direct_unearned_override)
        & (~ssi_u_opaque_row)
    )
    earned_raw_val = person("medicaid_ltss_qit_adjusted_earned_income", period)
    unearned_raw_val = person("medicaid_ltss_qit_adjusted_unearned_income", period)
    earned = where(
        state == states.AZ,
        _recover_cents_az(earned_raw_val),
        _recover_cents(earned_raw_val),
    )
    unearned = where(
        state == states.AZ,
        _recover_cents_az(unearned_raw_val),
        _recover_cents(unearned_raw_val),
    )
    # Apply float64 precision residuals for directly supplied QIT-adjusted
    # earned/unearned income above $131,072 in LA/WV/MD (e.g., WV
    # $300,000.01 - $297,018.00 excluded = $2,982.01 > $2,982 cap).
    b10_qit_state = (
        (state == states.LA)
        | (state == states.WV)
        | (state == states.MD)
        | (state == states.NC)
        | (state == states.KS)
        | (state == states.NE)
        | (state == states.UT)
        | (state == states.MT)
        | (state == states.ND)
        | (state == states.MA)
        | (state == states.MN)
        | (state == states.MO)
        | (state == states.CT)
        | (state == states.IL)
        | (state == states.ME)
        | (state == states.NH)
        | (state == states.VT)
        | (state == states.HI)
        | (state == states.DC)
    )
    if np.any(b10_qit_state):
        sim_qit = getattr(person, "simulation", None)
        bn_qit = getattr(sim_qit, "branch_name", "default")
        qe_h = (
            person.get_holder("medicaid_ltss_qit_adjusted_earned_income")
            if sim_qit is not None
            else None
        )
        qu_h = (
            person.get_holder("medicaid_ltss_qit_adjusted_unearned_income")
            if sim_qit is not None
            else None
        )
        qe_direct = qe_h is not None and period in (
            set(qe_h.get_input_periods(branch_name=bn_qit))
            & set(qe_h.get_known_periods(branch_name=bn_qit))
        )
        qu_direct = qu_h is not None and period in (
            set(qu_h.get_input_periods(branch_name=bn_qit))
            & set(qu_h.get_known_periods(branch_name=bn_qit))
        )
        if qe_direct:
            qe_f32 = np.asarray(earned_raw_val, dtype=np.float32)
            qe_res = np.asarray(
                person(
                    "medicaid_ltss_qit_adjusted_earned_income_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            qe_max_ulp = (
                float(np.spacing(np.max(np.abs(qe_f32)))) if qe_f32.size else 0.0
            )
            qe_lim = np.maximum(
                512.0 * np.spacing(np.abs(qe_f32)).astype(np.float64),
                8.0 * qe_max_ulp,
            )
            qe_res_ok = (
                b10_qit_state
                & (qe_res != 0.0)
                & (np.abs(qe_res.astype(np.float64)) <= qe_lim)
            )
            earned = np.where(
                qe_res_ok,
                qe_f32.astype(np.float64) + qe_res.astype(np.float64),
                earned,
            )
        else:
            ge_f32 = np.asarray(earned_raw_val, dtype=np.float32)
            ge_h = (
                person.get_holder("medicaid_ltss_gross_earned_income")
                if sim_qit is not None
                else None
            )
            ge_dir = ge_h is not None and period in (
                set(ge_h.get_input_periods(branch_name=bn_qit))
                & set(ge_h.get_known_periods(branch_name=bn_qit))
            )
            ge_ov = person("medicaid_ltss_gross_earned_income_override", period)
            rep_e_v = person("medicaid_ltss_reported_gross_earned_income", period)
            ge_res = np.where(
                ge_dir,
                person("medicaid_ltss_gross_earned_income_precision_residual", period),
                np.where(
                    ge_ov >= 0,
                    person(
                        "medicaid_ltss_gross_earned_income_override_precision_residual",
                        period,
                    ),
                    np.where(
                        rep_e_v >= 0,
                        person(
                            "medicaid_ltss_reported_gross_earned_income_precision_residual",
                            period,
                        ),
                        0.0,
                    ),
                ),
            )
            ge_max_ulp = (
                float(np.spacing(np.max(np.abs(ge_f32)))) if ge_f32.size else 0.0
            )
            ge_lim = np.maximum(
                512.0 * np.spacing(np.abs(ge_f32)).astype(np.float64),
                8.0 * ge_max_ulp,
            )
            ge_res_ok = (
                b10_qit_state
                & (ge_res != 0.0)
                & (np.abs(ge_res.astype(np.float64)) <= ge_lim)
            )
            earned = np.where(
                ge_res_ok,
                ge_f32.astype(np.float64) + ge_res.astype(np.float64),
                earned,
            )
        if qu_direct:
            qu_f32 = np.asarray(unearned_raw_val, dtype=np.float32)
            qu_res = np.asarray(
                person(
                    "medicaid_ltss_qit_adjusted_unearned_income_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            qu_max_ulp = (
                float(np.spacing(np.max(np.abs(qu_f32)))) if qu_f32.size else 0.0
            )
            qu_lim = np.maximum(
                512.0 * np.spacing(np.abs(qu_f32)).astype(np.float64),
                8.0 * qu_max_ulp,
            )
            qu_res_ok = (
                b10_qit_state
                & (qu_res != 0.0)
                & (np.abs(qu_res.astype(np.float64)) <= qu_lim)
            )
            unearned = np.where(
                qu_res_ok,
                qu_f32.astype(np.float64) + qu_res.astype(np.float64),
                unearned,
            )
        else:
            gu_f32 = np.asarray(unearned_raw_val, dtype=np.float32)
            gu_h = (
                person.get_holder("medicaid_ltss_gross_unearned_income")
                if sim_qit is not None
                else None
            )
            gu_dir = gu_h is not None and period in (
                set(gu_h.get_input_periods(branch_name=bn_qit))
                & set(gu_h.get_known_periods(branch_name=bn_qit))
            )
            gu_ov = person("medicaid_ltss_gross_unearned_income_override", period)
            rep_u_v = person("medicaid_ltss_reported_gross_unearned_income", period)
            gu_res = np.where(
                gu_dir,
                person(
                    "medicaid_ltss_gross_unearned_income_precision_residual", period
                ),
                np.where(
                    gu_ov >= 0,
                    person(
                        "medicaid_ltss_gross_unearned_income_override_precision_residual",
                        period,
                    ),
                    np.where(
                        rep_u_v >= 0,
                        person(
                            "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                            period,
                        ),
                        0.0,
                    ),
                ),
            )
            gu_max_ulp = (
                float(np.spacing(np.max(np.abs(gu_f32)))) if gu_f32.size else 0.0
            )
            gu_lim = np.maximum(
                512.0 * np.spacing(np.abs(gu_f32)).astype(np.float64),
                8.0 * gu_max_ulp,
            )
            gu_res_ok = (
                b10_qit_state
                & (gu_res != 0.0)
                & (np.abs(gu_res.astype(np.float64)) <= gu_lim)
            )
            unearned = np.where(
                gu_res_ok,
                gu_f32.astype(np.float64) + gu_res.astype(np.float64),
                unearned,
            )
    gross_earned_raw = person("medicaid_ltss_gross_earned_income", period)
    gross_earned_f64 = _recover_cents(max_(gross_earned_raw, 0))
    _sim_ge = getattr(person, "simulation", None)
    if _sim_ge is not None and not _has_direct_input(
        "medicaid_ltss_gross_earned_income", period
    ):
        _ge_h = person.get_holder("medicaid_ltss_gross_earned_income")
        _ge_hit = None
        _ge_b = getattr(_ge_h, "_ltss_bound_exact64", None)
        if isinstance(_ge_b, dict) and period in _ge_b:
            _b_cand = _ge_b[period]
            if (
                isinstance(_b_cand, tuple)
                and len(_b_cand) == 2
                and np.array_equal(
                    np.asarray(gross_earned_raw, dtype=np.float32),
                    _b_cand[0],
                    equal_nan=True,
                )
            ):
                _ge_hit = _b_cand
        _ge_c = getattr(_ge_h, "_ltss_exact64_cache", None)
        if _ge_hit is None and isinstance(_ge_c, dict):
            _cur_ge = _sim_ge
            while _cur_ge is not None:
                _cand_ge = _ge_c.get(
                    (
                        id(_cur_ge),
                        getattr(_cur_ge, "branch_name", "default"),
                        period,
                        getattr(_cur_ge, "_inputs_set", 0),
                        getattr(_cur_ge, "_ltss_drop_gen", 0),
                    )
                )
                if _cand_ge is not None and np.array_equal(
                    np.asarray(gross_earned_raw, dtype=np.float32),
                    _cand_ge[0],
                    equal_nan=True,
                ):
                    _ge_hit = _cand_ge
                    break
                _cur_ge = getattr(_cur_ge, "parent_branch", None)
        if _ge_hit is not None:
            gross_earned_f64 = np.maximum(_ge_hit[1], 0.0)
            if not _has_direct_input(
                "medicaid_ltss_qit_adjusted_earned_income", period
            ) and _is_unmodified_baseline(
                "medicaid_ltss_qit_adjusted_earned_income", period
            ):
                _qit_e_dep = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_earned_income_deposited_to_qit",
                            period,
                        ),
                        0,
                    )
                )
                _qit_e_ex = _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_exempt_earned_income_deposited_to_qit",
                            period,
                        ),
                        0,
                    )
                )
                _qit_e_net = np.minimum(
                    np.maximum(_qit_e_dep - _qit_e_ex, 0.0),
                    gross_earned_f64,
                )
                _exact_e_qit = np.maximum(gross_earned_f64 - _qit_e_net, 0.0)
                earned = where(
                    np.asarray(earned_raw_val, dtype=np.float32)
                    == _exact_e_qit.astype(np.float32),
                    _exact_e_qit,
                    earned,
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
    f64_annual_state = (state != states.DE) & (state != states.AZ)
    in_used_annual_earned = (
        f64_annual_state
        & (reported_earned_eff == -1)
        & (person("medicaid_ltss_gross_earned_income_override", period) < 0)
        & (not in_direct_earned_override)
    )
    in_used_annual_unearned = (
        f64_annual_state
        & (reported_unearned_eff == -1)
        & (person("medicaid_ltss_gross_unearned_income_override", period) < 0)
        & (not in_direct_unearned_override)
    )
    batch3_state = (state == states.GA) | (state == states.IN) | (state == states.ID)
    batch4_state = (state == states.AZ) | (state == states.TN) | (state == states.NM)

    def _month_scoped_batch3(var_name, raw_values):
        sim = getattr(person, "simulation", None)
        holder = person.get_holder(var_name) if sim is not None else None
        if sim is not None:
            v_obj = sim.tax_benefit_system.variables.get(var_name)
            if v_obj is not None and (
                (
                    v_obj.get_formula(period) is not None
                    and not _ltss_formula_returned_none(sim, holder, period)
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
        input_periods = (
            holder.get_input_periods(branch_name=branch_name)
            if holder is not None
            else ()
        )
        if period in input_periods or period.this_year in input_periods:
            return raw_values
        batch5_state = (
            (state == states.SD)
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
            | (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.NC)
            | (state == states.KS)
            | (state == states.NE)
        )
        return where(
            batch3_state | batch4_state | batch5_state,
            np.zeros_like(raw_values),
            raw_values,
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
        tn_nm_non_se_sum = np.zeros_like(earned, dtype=np.float64)
        tn_nm_se_sum = np.zeros_like(earned, dtype=np.float64)
        unique_cent_e_state = (
            (state == states.TN)
            | (state == states.NM)
            | (state == states.AK)
            | (state == states.IA)
            | (state == states.NV)
            | (state == states.SC)
        )
        has_tn_nm_earned = False
        if np.any(in_used_annual_earned & unique_cent_e_state):
            has_tn_nm_earned = True
        for source in earned_sources:
            if source in tbs_vars:
                val = _exact_annual_64(source)
                val_tn_nm = (
                    _exact_annual_64(source, recover_fn=_recover_cents_az)
                    if has_tn_nm_earned
                    else val
                )
            else:
                p_val = np.full_like(
                    earned,
                    float(
                        person.simulation.tax_benefit_system.parameters.get_child(
                            source
                        )(year)
                    ),
                    dtype=np.float64,
                )
                val = p_val
                val_tn_nm = p_val
            raw_earned_sum = raw_earned_sum + val
            if source in se_source_names:
                se_sum = se_sum + val
                tn_nm_se_sum = tn_nm_se_sum + val_tn_nm
            else:
                non_se_sum = non_se_sum + val
                tn_nm_non_se_sum = tn_nm_non_se_sum + val_tn_nm
        for extra_se_source in (
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        ):
            if extra_se_source not in earned_sources and extra_se_source in tbs_vars:
                se_sum = se_sum + _exact_annual_64(extra_se_source)
                if has_tn_nm_earned:
                    tn_nm_se_sum = tn_nm_se_sum + _exact_annual_64(
                        extra_se_source, recover_fn=_recover_cents_az
                    )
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
        tn_nm_nese_se_sum = np.where(
            tn_nm_se_sum > 0.0,
            tn_nm_se_sum * nese_factor,
            tn_nm_se_sum,
        )
        batch3_earned_sum = non_se_sum + nese_se_sum
        tn_nm_earned_sum = tn_nm_non_se_sum + tn_nm_nese_se_sum
        if "employment_income" in earned_sources:
            raw_earned_sum = raw_earned_sum - pretax_offset
            batch3_earned_sum = batch3_earned_sum - pretax_offset
            if has_tn_nm_earned:
                wages_tn_nm = np.maximum(
                    _exact_annual_64("employment_income", recover_fn=_recover_cents_az),
                    0.0,
                )
                pretax_tn_nm_sum = np.zeros_like(earned, dtype=np.float64)
                for pt_src in fica_pretax_sources:
                    if pt_src in tbs_vars:
                        pretax_tn_nm_sum = pretax_tn_nm_sum + _exact_annual_64(
                            pt_src, recover_fn=_recover_cents_az
                        )
                pretax_tn_nm = np.maximum(pretax_tn_nm_sum, 0.0)
                tn_nm_earned_sum = tn_nm_earned_sum - np.minimum(
                    wages_tn_nm, pretax_tn_nm
                )
        selected_earned_sum = where(
            batch3_state,
            batch3_earned_sum,
            where(
                unique_cent_e_state,
                tn_nm_earned_sum,
                raw_earned_sum,
            ),
        )
        ssi_e_override_mask = _ssi_direct_override_mask("ssi_earned_income", year)
        if all_earned_vars or np.any(ssi_e_override_mask):
            try:
                raw_ssi_e = person("ssi_earned_income", year)
                ssi_e_val = where(
                    unique_cent_e_state,
                    _recover_cents_az(raw_ssi_e),
                    _recover_cents(raw_ssi_e),
                )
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
        in_e_dep_raw = _month_scoped_batch3(
            "medicaid_ltss_earned_income_deposited_to_qit",
            person("medicaid_ltss_earned_income_deposited_to_qit", period),
        )
        in_e_dep_res = person(
            "medicaid_ltss_earned_income_deposited_to_qit_precision_residual",
            period,
        )
        in_e_dep_64 = np.where(
            in_e_dep_res != 0,
            np.maximum(
                np.asarray(in_e_dep_raw, dtype=np.float32).astype(np.float64)
                + np.asarray(in_e_dep_res, dtype=np.float32).astype(np.float64),
                0.0,
            ),
            _recover_unique_cent(max_(in_e_dep_raw, 0)),
        )
        in_e_dep = np.minimum(
            np.maximum(
                in_e_dep_64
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
        is_temp_hosp_from_ltss_facility = person(
            "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
            period,
        ) | person(
            "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
            period,
        )
        hosp_at_e = ltss_is_hospital_inpatient_at(person, period, parameters)
        hospital_no_qit = (
            (
                (state == states.TN)
                & _month_scoped_batch3(
                    "medicaid_ltss_is_hospital_inpatient",
                    hosp_at_e,
                )
                & (~is_temp_hosp_from_ltss_facility)
            )
            | (
                (state == states.MS)
                & person("ms_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & hosp_at_e
            )
            | ((state == states.WY) & hosp_at_e)
            | (
                (state == states.SC)
                & person("sc_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & hosp_at_e
            )
        )
        wy_hospice_no_qit_e = (state == states.WY) & (
            person("wy_medicaid_ltss_is_hospice", period)
            | person("wy_medicaid_ltss_is_state_hospital_inpatient", period)
        )
        e_no_qit = (
            person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
            | person("or_medicaid_ltss_income_trust_invalid", period)
            | person("ok_medicaid_ltss_income_trust_invalid", period)
            | person("ia_medicaid_ltss_mait_invalid", period)
            | hospital_no_qit
            | wy_hospice_no_qit_e
            | (state == states.WA)
            | (state == states.VA)
            | (state == states.PA)
            | (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
            | (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.NC)
            | (state == states.KS)
            | (state == states.NE)
            | (state == states.CT)
            | (state == states.IL)
            | (state == states.ME)
            | (state == states.NH)
            | (state == states.VT)
            | (state == states.HI)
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
        in_unearned_sum = np.zeros_like(unearned, dtype=np.float64)
        tn_nm_unearned_sum = np.zeros_like(unearned, dtype=np.float64)
        unique_cent_u_state = (
            (state == states.TN)
            | (state == states.NM)
            | (state == states.AK)
            | (state == states.IA)
            | (state == states.NV)
            | (state == states.SC)
        )
        has_tn_nm = False
        if np.any(in_used_annual_unearned & unique_cent_u_state):
            has_tn_nm = True
        ssi_u_override_mask = _ssi_direct_override_mask("ssi_unearned_income", year)
        if np.any(in_used_annual_unearned & (~ssi_u_override_mask)):
            unearned_sources = parameters(year).gov.ssa.ssi.income.sources.unearned
            for source in unearned_sources:
                if source in tbs_vars:
                    val = _exact_annual_64(source)
                    in_unearned_sum = in_unearned_sum + np.maximum(val, 0.0)
                    if has_tn_nm:
                        tn_nm_unearned_sum = tn_nm_unearned_sum + np.maximum(
                            _exact_annual_64(source, recover_fn=_recover_cents_az),
                            0.0,
                        )
                else:
                    param_val = float(
                        person.simulation.tax_benefit_system.parameters.get_child(
                            source
                        )(year)
                    )
                    in_unearned_sum = in_unearned_sum + np.maximum(
                        np.full_like(unearned, param_val, dtype=np.float64), 0.0
                    )
                    if has_tn_nm:
                        tn_nm_unearned_sum = tn_nm_unearned_sum + np.maximum(
                            np.full_like(unearned, param_val, dtype=np.float64), 0.0
                        )
        selected_unearned_sum = where(
            unique_cent_u_state,
            tn_nm_unearned_sum,
            in_unearned_sum,
        )
        try:
            _ssi_u_is_mo = (
                ssi_u_obj is not None
                and getattr(ssi_u_obj, "definition_period", None) == MONTH
            )
            _ssi_u_yr_direct = _has_direct_input("ssi_unearned_income", year)
            if _ssi_u_is_mo and not _ssi_u_yr_direct:
                _yr_n = year.start.year
                _mo_sum_az = np.zeros_like(unearned, dtype=np.float64)
                _mo_sum_std = np.zeros_like(unearned, dtype=np.float64)
                for _mi in range(1, 13):
                    _mv = person("ssi_unearned_income", f"{_yr_n}-{_mi:02d}")
                    _mo_sum_az = _mo_sum_az + _recover_cents_az(_mv)
                    _mo_sum_std = _mo_sum_std + _recover_cents(_mv)
                ssi_u_val = where(
                    unique_cent_u_state,
                    _mo_sum_az,
                    _mo_sum_std,
                )
            else:
                ssi_u_val = where(
                    unique_cent_u_state,
                    _recover_cents_az(person("ssi_unearned_income", year)),
                    _recover_cents(person("ssi_unearned_income", year)),
                )
        except AttributeError:
            _sh = (
                getattr(person.simulation, "_store_history", None)
                if getattr(person, "simulation", None) is not None
                else None
            )
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store("ssi_unearned_income", year, next_sequence_number())
            ssi_u_val = selected_unearned_sum
        in_gross_unearned = np.maximum(
            where(
                ssi_u_override_mask
                | (_ssi_u_is_mo and (ssi_u_overridden or ssi_u_direct_any)),
                ssi_u_val,
                selected_unearned_sum,
            )
            / float(MONTHS_IN_YEAR),
            0.0,
        )
        gross_unearned_f64 = where(
            in_used_annual_unearned, in_gross_unearned, gross_unearned_f64
        )
        _in_u_dep_raw = _month_scoped_batch3(
            "medicaid_ltss_unearned_income_deposited_to_qit",
            person("medicaid_ltss_unearned_income_deposited_to_qit", period),
        )
        _in_u_dep_res = (
            np.asarray(
                person(
                    "medicaid_ltss_unearned_income_deposited_to_qit_precision_residual",
                    period,
                ),
                dtype=np.float64,
            )
            if "medicaid_ltss_unearned_income_deposited_to_qit_precision_residual"
            in tbs_vars
            else np.zeros_like(in_gross_unearned, dtype=np.float64)
        )
        _in_u_dep_64 = np.where(
            _in_u_dep_res != 0.0,
            np.maximum(
                np.asarray(_in_u_dep_raw, dtype=np.float64) + _in_u_dep_res,
                0.0,
            ),
            _recover_unique_cent(max_(_in_u_dep_raw, 0)),
        )
        in_u_dep = np.minimum(
            np.maximum(
                _in_u_dep_64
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
        is_temp_hosp_from_ltss_u = person(
            "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
            period,
        ) | person(
            "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
            period,
        )
        hosp_at_u = ltss_is_hospital_inpatient_at(person, period, parameters)
        wy_hospice_no_qit_u = (state == states.WY) & (
            person("wy_medicaid_ltss_is_hospice", period)
            | person("wy_medicaid_ltss_is_state_hospital_inpatient", period)
        )
        u_no_qit = (
            person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
            | person("co_medicaid_ltss_income_trust_invalid", period)
            | person("or_medicaid_ltss_income_trust_invalid", period)
            | person("ok_medicaid_ltss_income_trust_invalid", period)
            | person("ia_medicaid_ltss_mait_invalid", period)
            | (
                (
                    (state == states.TN)
                    & _month_scoped_batch3(
                        "medicaid_ltss_is_hospital_inpatient",
                        hosp_at_u,
                    )
                    & (~is_temp_hosp_from_ltss_u)
                )
                | (
                    (state == states.MS)
                    & person(
                        "ms_medicaid_ltss_is_acute_care_only_hospital_stay", period
                    )
                    & hosp_at_u
                )
                | ((state == states.WY) & hosp_at_u)
                | (
                    (state == states.SC)
                    & person(
                        "sc_medicaid_ltss_is_acute_care_only_hospital_stay", period
                    )
                    & hosp_at_u
                )
            )
            | wy_hospice_no_qit_u
            | (state == states.WA)
            | (state == states.VA)
            | (state == states.PA)
            | (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
            | (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.NC)
            | (state == states.KS)
            | (state == states.NE)
            | (state == states.CT)
            | (state == states.IL)
            | (state == states.ME)
            | (state == states.NH)
            | (state == states.VT)
            | (state == states.HI)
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
    if np.any((state == states.AZ) & used_annual_earned):
        earned_sources = parameters(year).gov.ssa.ssi.income.sources.earned
        az_all_earned_vars = all(source in tbs_vars for source in earned_sources)
        az_ssi_e_override_mask = _ssi_direct_override_mask("ssi_earned_income", year)
        az_ssi_e_any_overridden = False
        if np.any(az_ssi_e_override_mask):
            az_ssi_e_any_overridden = True
        az_p_se = parameters(year).gov.irs.self_employment
        az_nese_factor = 1.0 - 0.5 * (
            float(az_p_se.rate.social_security) + float(az_p_se.rate.medicare)
        )
        az_se_source_names = {
            "self_employment_income",
            "sstb_self_employment_income",
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        }
        az_earned_sum = np.zeros_like(earned, dtype=np.float64)
        if not np.all(az_ssi_e_override_mask):
            az_non_se_sum = np.zeros_like(earned, dtype=np.float64)
            az_se_sum = np.zeros_like(earned, dtype=np.float64)
            for source in earned_sources:
                val = (
                    _exact_annual_64(source, recover_fn=_recover_cents_az)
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
                if source in az_se_source_names:
                    az_se_sum = az_se_sum + val
                else:
                    az_non_se_sum = az_non_se_sum + val
            for extra_se_source in (
                "farm_operations_income",
                "partnership_self_employment_net_earnings",
            ):
                if (
                    extra_se_source not in earned_sources
                    and extra_se_source in tbs_vars
                ):
                    az_se_sum = az_se_sum + _exact_annual_64(
                        extra_se_source, recover_fn=_recover_cents_az
                    )
            az_nese_se_sum = np.where(
                az_se_sum > 0.0,
                az_se_sum * az_nese_factor,
                az_se_sum,
            )
            az_earned_sum = az_non_se_sum + az_nese_se_sum
            if "employment_income" in earned_sources:
                az_wages = np.maximum(
                    _exact_annual_64("employment_income", recover_fn=_recover_cents_az),
                    0.0,
                )
                az_pretax_sum = np.zeros_like(earned, dtype=np.float64)
                for pt_src in parameters(
                    year
                ).gov.irs.gross_income.fica_pre_tax_contributions:
                    if pt_src in tbs_vars:
                        az_pretax_sum = az_pretax_sum + _exact_annual_64(
                            pt_src, recover_fn=_recover_cents_az
                        )
                az_pretax = np.maximum(az_pretax_sum, 0.0)
                az_earned_sum = az_earned_sum - np.minimum(az_wages, az_pretax)
        if az_all_earned_vars or az_ssi_e_any_overridden:
            try:
                ssi_e_val = _recover_cents_az(person("ssi_earned_income", year))
            except AttributeError:
                ssi_e_val = az_earned_sum
                _sh = getattr(person.simulation, "_store_history", None)
                if _sh is not None:
                    from policyengine_core.data_storage.store_history import (
                        next_sequence_number,
                    )

                    _sh.record_store("ssi_earned_income", year, next_sequence_number())
        else:
            ssi_e_val = az_earned_sum
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store("ssi_earned_income", year, next_sequence_number())
        az_annual_earned = where(az_ssi_e_override_mask, ssi_e_val, az_earned_sum)
        az_gross_earned = np.maximum(az_annual_earned / float(MONTHS_IN_YEAR), 0.0)
        gross_earned_f64 = where(
            (state == states.AZ) & used_annual_earned,
            az_gross_earned,
            gross_earned_f64,
        )
        az_e_dep = np.minimum(
            np.maximum(
                _recover_cents_az(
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
                - _recover_cents_az(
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
            az_gross_earned,
        )
        earned = where(
            (state == states.AZ) & used_annual_earned,
            np.maximum(az_gross_earned - az_e_dep, 0.0),
            earned,
        )
    if np.any((state == states.AZ) & used_annual_unearned):
        az_all_unearned_supported = all(
            (
                source in tbs_vars
                and (
                    getattr(getattr(tbs_vars[source], "entity", None), "key", None)
                    == "person"
                    or hasattr(
                        person,
                        getattr(getattr(tbs_vars[source], "entity", None), "key", ""),
                    )
                )
            )
            or (
                source not in tbs_vars
                and getattr(person, "simulation", None) is not None
            )
            for source in effective_unearned_sources
        )
        az_unearned_sum = np.zeros_like(unearned, dtype=np.float64)

        def _eval_az_source_tree_64(
            src_name,
            path_stack,
            parent_is_monthly=False,
            parent_ent="person",
            active_months_mask=None,
        ):
            if src_name in path_stack:
                return np.zeros((12, n_people), dtype=np.float64), "person"
            if src_name not in tbs_vars:
                param_node = person.simulation.tax_benefit_system.parameters.get_child(
                    src_name
                )
                if parent_is_monthly:
                    from policyengine_core.periods import period as pe_period

                    yr_num = year.start.year
                    p_12 = np.zeros((12, n_people), dtype=np.float64)
                    for m in range(1, 13):
                        if (
                            active_months_mask is not None
                            and not active_months_mask[m - 1]
                        ):
                            continue
                        raw_pm = param_node(pe_period(f"{yr_num}-{m:02d}"))
                        p_m = 0.0 if raw_pm is None else float(raw_pm)
                        p_12[m - 1, :] = p_m * float(MONTHS_IN_YEAR)
                    return p_12, parent_ent
                raw_py = param_node(year)
                p_val = 0.0 if raw_py is None else float(raw_py)
                return np.full((12, n_people), p_val, dtype=np.float64), parent_ent
            src_obj = tbs_vars[src_name]
            src_ent = getattr(getattr(src_obj, "entity", None), "key", "person")
            if _wrapper_is_inactive(src_name, src_obj):
                return np.zeros((12, n_people), dtype=np.float64), src_ent
            src_is_monthly = getattr(src_obj, "definition_period", None) == MONTH
            raw_default = getattr(src_obj, "default_value", 0.0)
            try:
                src_def_val = (
                    float(raw_default) * float(MONTHS_IN_YEAR)
                    if src_is_monthly
                    else float(raw_default)
                )
            except (TypeError, ValueError):
                src_def_val = 0.0
            step_months = _wrapper_active_months(src_obj, src_ent)
            direct_months = _wrapper_direct_input_months(src_name, src_ent, src_obj)
            if not np.any(step_months) and not np.any(direct_months):
                return np.full((12, n_people), src_def_val, dtype=np.float64), src_ent
            formula_m = _wrapper_formula_months(src_obj)
            dm_2d = (
                direct_months[:, None] if np.ndim(direct_months) == 1 else direct_months
            )
            raw_sub = getattr(src_obj, "adds", None)
            sub_per_m, sub_union = _resolve_adds_by_month(raw_sub, src_is_monthly)
            can_expand_m = step_months & (~dm_2d) & (~formula_m[:, None])
            if (
                not getattr(src_obj, "subtracts", None)
                and sub_union
                and np.any(can_expand_m)
            ):
                tot_12 = np.zeros((12, n_people), dtype=np.float64)
                for sub_name in dict.fromkeys(sub_union):
                    sub_counts = [sub_per_m[m].count(sub_name) for m in range(12)]
                    sub_active_m = [c > 0 for c in sub_counts]
                    sub_12, sub_ent = _eval_az_source_tree_64(
                        sub_name,
                        path_stack | {src_name},
                        parent_is_monthly=src_is_monthly,
                        parent_ent=src_ent,
                        active_months_mask=sub_active_m,
                    )
                    sub_mult = np.array(sub_counts, dtype=np.float64)[:, None]
                    sub_12 = sub_12 * sub_mult
                    if src_ent != "person" and src_ent != sub_ent:
                        grp = getattr(person, src_ent)
                        scale = (
                            np.maximum(
                                np.asarray(
                                    getattr(person, sub_ent).nb_persons(),
                                    dtype=np.float64,
                                ),
                                1.0,
                            )
                            if sub_ent != "person"
                            else 1.0
                        )
                        agg_12 = np.empty_like(sub_12)
                        for m in range(12):
                            agg_12[m] = np.asarray(
                                grp.sum(sub_12[m] / scale), dtype=np.float64
                            )
                        tot_12 = tot_12 + agg_12
                    else:
                        tot_12 = tot_12 + sub_12
                out_12 = np.where(can_expand_m, tot_12, src_def_val)
                opaque_m = (formula_m[:, None] & step_months) | dm_2d
                if src_is_monthly and np.any(opaque_m):
                    ent_obj = (
                        person if src_ent == "person" else getattr(person, src_ent)
                    )
                    for m_idx in range(12):
                        if np.any(opaque_m[m_idx]):
                            m_p = f"{year}-{m_idx + 1:02d}"
                            m_val = _recover_cents_az(ent_obj(src_name, m_p)) * float(
                                MONTHS_IN_YEAR
                            )
                            out_12[m_idx] = np.where(
                                opaque_m[m_idx], m_val, out_12[m_idx]
                            )
                return out_12, src_ent
            if src_is_monthly:
                ent_obj = person if src_ent == "person" else getattr(person, src_ent)
                m_12 = np.zeros((12, n_people), dtype=np.float64)
                for m_idx in range(12):
                    m_p = f"{year}-{m_idx + 1:02d}"
                    m_12[m_idx] = _recover_cents_az(ent_obj(src_name, m_p)) * float(
                        MONTHS_IN_YEAR
                    )
                return np.where(step_months | dm_2d, m_12, src_def_val), src_ent
            leaf_val = _exact_annual_64(src_name, recover_fn=_recover_cents_az)
            leaf_12 = np.broadcast_to(leaf_val[None, :], (12, n_people)).copy()
            return leaf_12, src_ent

        az_need_unearned_sources = False
        if np.any(
            (state == states.AZ) & used_annual_unearned & (~ssi_u_direct_row_mask)
        ):
            az_need_unearned_sources = True
        if not ssi_u_opaque and az_all_unearned_supported and az_need_unearned_sources:
            ssi_u_is_monthly = (
                ssi_u_obj is not None
                and getattr(ssi_u_obj, "definition_period", None) == MONTH
            )
            az_unearned_12 = np.zeros((12, n_people), dtype=np.float64)
            for source in dict.fromkeys(effective_unearned_sources):
                src_counts = (
                    [resolved_ssi_u_adds_per_m[m].count(source) for m in range(12)]
                    if (ssi_u_reformed_adds and resolved_ssi_u_adds_per_m is not None)
                    else [effective_unearned_sources.count(source)] * 12
                )
                src_active_m = [c > 0 for c in src_counts]
                src_12, _ = _eval_az_source_tree_64(
                    source,
                    frozenset(),
                    parent_is_monthly=ssi_u_is_monthly,
                    parent_ent="person",
                    active_months_mask=src_active_m,
                )
                src_mult = np.array(src_counts, dtype=np.float64)[:, None]
                src_12 = src_12 * src_mult
                az_unearned_12 = az_unearned_12 + np.maximum(src_12, 0.0)
            if ssi_u_direct_any:
                from policyengine_core.periods import period as pe_period

                yr_num = year.start.year
                for m_idx in np.flatnonzero(ssi_u_opaque_months):
                    m_per = pe_period(f"{yr_num}-{int(m_idx) + 1:02d}")
                    az_unearned_12[m_idx] = _recover_cents_az(
                        person("ssi_unearned_income", m_per)
                    ) * float(MONTHS_IN_YEAR)
            _ssi_u_def_raw = float(getattr(ssi_u_obj, "default_value", 0.0) or 0.0)
            _ssi_u_def_12 = (
                _ssi_u_def_raw * float(MONTHS_IN_YEAR)
                if getattr(ssi_u_obj, "definition_period", None) == MONTH
                else _ssi_u_def_raw
            )
            az_unearned_sum = np.where(
                ssi_u_root_months | ssi_u_opaque_months[:, None],
                az_unearned_12,
                _ssi_u_def_12,
            ).mean(axis=0)
        try:
            _az_ssi_u_is_mo = (
                ssi_u_obj is not None
                and getattr(ssi_u_obj, "definition_period", None) == MONTH
            )
            _az_ssi_u_yr_direct = _has_direct_input("ssi_unearned_income", year)
            if _az_ssi_u_is_mo and not _az_ssi_u_yr_direct:
                _az_yr_n = year.start.year
                ssi_u_val = np.zeros_like(unearned, dtype=np.float64)
                for _mi in range(1, 13):
                    ssi_u_val = ssi_u_val + _recover_cents_az(
                        person("ssi_unearned_income", f"{_az_yr_n}-{_mi:02d}")
                    )
            else:
                ssi_u_val = _recover_cents_az(person("ssi_unearned_income", year))
        except AttributeError:
            _sh = (
                getattr(person.simulation, "_store_history", None)
                if getattr(person, "simulation", None) is not None
                else None
            )
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store("ssi_unearned_income", year, next_sequence_number())
            ssi_u_val = az_unearned_sum
        az_annual_unearned = (
            ssi_u_val
            if (ssi_u_opaque or not az_all_unearned_supported)
            else (
                where(ssi_u_direct_row_mask, ssi_u_val, az_unearned_sum)
                if ssi_u_partial_year_direct
                else az_unearned_sum
            )
        )
        az_gross_unearned = np.maximum(az_annual_unearned / float(MONTHS_IN_YEAR), 0.0)
        gross_unearned_f64 = where(
            (state == states.AZ) & used_annual_unearned,
            az_gross_unearned,
            gross_unearned_f64,
        )
        az_u_dep = np.minimum(
            np.maximum(
                _recover_cents_az(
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
                - _recover_cents_az(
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
            az_gross_unearned,
        )
        unearned = where(
            (state == states.AZ) & used_annual_unearned,
            np.maximum(az_gross_unearned - az_u_dep, 0.0),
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
        | (state == states.LA)
        | (state == states.WV)
        | (state == states.MD)
        | (state == states.NC)
        | (state == states.KS)
        | (state == states.NE)
        | (state == states.MA)
        | (state == states.CT)
        | (state == states.IL)
        | (state == states.ME)
        | (state == states.NH)
        | (state == states.VT)
        | (state == states.HI)
        | (state == states.DC)
    )
    sc_avg_raw = _recover_cents(
        person("sc_medicaid_ltss_continuing_averaged_monthly_income", period)
    )
    sc_use_avg = (
        (state == states.SC)
        & ~person("medicaid_ltss_is_initial_eligibility_determination", period)
        & (sc_avg_raw >= 0.0)
    )
    sc_avg_va_aa_raw = _recover_cents(
        max_(
            person(
                "sc_medicaid_ltss_continuing_averaged_va_aid_and_attendance", period
            ),
            0,
        )
    )
    va_aa_excluded = where(
        sc_use_avg,
        np.minimum(sc_avg_va_aa_raw, sc_avg_raw),
        where(
            va_aa_state,
            np.minimum(
                va_aa_raw,
                np.maximum(unearned - oregon_excluded, 0.0),
            ),
            0.0,
        ),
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
    ky_temp_ssi_raw = _recover_cents(
        max_(person("ky_medicaid_ltss_temporary_ssi_and_supplements", period), 0)
    )
    ky_no_cs = (state == states.KY) & (
        ~person("medicaid_ltss_has_community_spouse", period)
    )
    in_ssi_excluded = where(
        state == states.IN,
        np.minimum(in_ssi_raw, np.maximum(unearned - va_aa_excluded, 0.0)),
        where(
            ky_no_cs,
            np.minimum(ky_temp_ssi_raw, np.maximum(unearned - va_aa_excluded, 0.0)),
            0.0,
        ),
    )
    # Arkansas MS H-112 (eff. 08/29/22) & 20 CFR 416.1103(a)(5)(i)-(ii):
    # qualifying LTCI medical reimbursements/restricted payments are
    # month-scoped for Arkansas (preserving Colorado carry-forward on the
    # shared input); MS H-401 disregards temporary first-3-month
    # institutional SSI continuation payments.
    ar_ltci_holder = (
        person.get_holder("medicaid_ltss_long_term_care_insurance_income")
        if getattr(person, "simulation", None) is not None
        else None
    )
    ar_ltci_periods = (
        ar_ltci_holder.get_input_periods(branch_name=branch_name)
        if ar_ltci_holder is not None
        else ()
    )
    ar_ltci_var = (
        person.simulation.tax_benefit_system.variables.get(
            "medicaid_ltss_long_term_care_insurance_income"
        )
        if getattr(person, "simulation", None) is not None
        else None
    )
    ar_ltci_abolished = False
    if ar_ltci_var is not None:
        if getattr(ar_ltci_var, "is_neutralized", False) or getattr(
            ar_ltci_var, "is_deleted", False
        ):
            ar_ltci_abolished = True
        else:
            ar_ltci_end = getattr(ar_ltci_var, "end", None)
            if ar_ltci_end is not None and str(ar_ltci_end) < str(period.start):
                ar_ltci_abolished = True
    if not ar_ltci_abolished:
        try:
            _ab_ltci = parameters(period).gov.abolitions
            if "medicaid_ltss_long_term_care_insurance_income" in _ab_ltci and bool(
                _ab_ltci["medicaid_ltss_long_term_care_insurance_income"]
            ):
                ar_ltci_abolished = True
        except Exception:
            pass
    ar_ltci_has_calc = (
        ar_ltci_var is not None
        and not ar_ltci_abolished
        and (
            ar_ltci_var.get_formula(period) is not None
            or bool(getattr(ar_ltci_var, "adds", None))
            or bool(getattr(ar_ltci_var, "subtracts", None))
        )
    )
    ar_ltci_covering_ps = [
        sp
        for sp in ar_ltci_periods
        if sp != period
        and sp != period.this_year
        and sp.start <= period.start
        and sp.stop >= period.stop
    ]
    ar_ltci_has_direct = (
        period in ar_ltci_periods
        or period.this_year in ar_ltci_periods
        or bool(ar_ltci_covering_ps)
    )
    ar_ltci_has_period = ar_ltci_has_calc or ar_ltci_has_direct
    ar_ltci_val = person("medicaid_ltss_long_term_care_insurance_income", period)
    ar_ltci_abolished = False
    if ar_ltci_var is not None:
        if getattr(ar_ltci_var, "is_neutralized", False):
            ar_ltci_abolished = True
        else:
            ar_ltci_end_chk = getattr(ar_ltci_var, "end", None)
            if ar_ltci_end_chk is not None and str(ar_ltci_end_chk) < str(period.start):
                ar_ltci_abolished = True
        if not ar_ltci_abolished:
            try:
                ar_ltci_abolished = bool(
                    parameters(period).gov.abolitions[
                        "medicaid_ltss_long_term_care_insurance_income"
                    ]
                )
            except Exception:
                pass
    if ar_ltci_abolished:
        ar_ltci_has_period = False
        ar_ltci_val = np.zeros_like(ar_ltci_val, dtype=np.float32)
    elif ar_ltci_has_direct:
        ar_ltci_sim = person.simulation
        ar_ltci_m_h = (
            person.get_holder("medicaid_ltss_ltci_explicit_input_marker")
            if ar_ltci_sim is not None
            else None
        )
        ar_ltci_m_ps = (
            set(ar_ltci_m_h.get_input_periods(branch_name=branch_name))
            if ar_ltci_m_h is not None
            else set()
        )
        ar_ltci_m_covering = [
            sp
            for sp in ar_ltci_m_ps
            if sp.start <= period.start and sp.stop >= period.stop
        ]
        ar_ltci_unit_matches = (
            ar_ltci_var is None
            or getattr(ar_ltci_var, "definition_period", None) == period.unit
        )
        if ar_ltci_m_covering and ar_ltci_unit_matches:
            from policyengine_us.system import _core_latest_input_key

            ar_ltci_exp_mask = np.zeros(ar_ltci_val.shape, dtype=bool)
            ar_ltci_resolved_val = np.array(ar_ltci_val, dtype=np.float32, copy=True)
            if period in ar_ltci_m_ps:
                ex_m_arr = ar_ltci_m_h.get_array(period, branch_name=branch_name)
                if ex_m_arr is not None:
                    ar_ltci_exp_mask = np.asarray(ex_m_arr, dtype=bool)
            ar_ltci_cov_other = sorted(
                (sp for sp in ar_ltci_m_covering if sp != period),
                key=lambda sp: _core_latest_input_key(sp, "month"),
                reverse=True,
            )
            ar_ltci_df_mask = None
            ar_ltci_df_spec = (
                getattr(ar_ltci_var, "defined_for", None)
                if ar_ltci_var is not None
                else None
            )
            if ar_ltci_df_spec is not None and ar_ltci_sim is not None:
                try:
                    ar_df_name = (
                        ar_ltci_df_spec
                        if isinstance(ar_ltci_df_spec, str)
                        else getattr(ar_ltci_df_spec, "name", None)
                    )
                    if ar_df_name is not None:
                        ar_df_raw = ar_ltci_sim.calculate(
                            ar_df_name, period, map_to=ar_ltci_var.entity.key
                        )
                        ar_df_arr = np.asarray(ar_df_raw)
                        ar_ltci_df_mask = (
                            ar_df_arr > 0
                            if ar_df_arr.dtype.kind in "iuf"
                            else ar_df_arr.astype(bool)
                        )
                except Exception:
                    ar_ltci_df_mask = None
            for sp_m in ar_ltci_cov_other:
                sp_m_arr = ar_ltci_m_h.get_array(sp_m, branch_name=branch_name)
                if sp_m_arr is None:
                    continue
                sp_take = (~ar_ltci_exp_mask) & np.asarray(sp_m_arr, dtype=bool)
                if ar_ltci_df_mask is not None:
                    sp_take = sp_take & ar_ltci_df_mask
                if not np.any(sp_take):
                    continue
                if sp_m in ar_ltci_periods and ar_ltci_holder is not None:
                    sp_v = ar_ltci_holder.get_array(sp_m, branch_name=branch_name)
                    if sp_v is not None:
                        ar_ltci_resolved_val = np.where(
                            sp_take,
                            np.asarray(sp_v, dtype=np.float32),
                            ar_ltci_resolved_val,
                        )
                        ar_ltci_exp_mask = ar_ltci_exp_mask | sp_take
                elif period in ar_ltci_periods:
                    ar_ltci_exp_mask = ar_ltci_exp_mask | sp_take
            ar_ltci_val = ar_ltci_resolved_val
            if np.any(~ar_ltci_exp_mask):
                if ar_ltci_has_calc:
                    ar_ltci_end = getattr(ar_ltci_var, "end", None)
                    ar_ltci_default = float(getattr(ar_ltci_var, "default_value", 0.0))
                    if ar_ltci_end is not None and str(ar_ltci_end) < str(period.start):
                        ar_ltci_fb = np.full(
                            ar_ltci_val.shape, ar_ltci_default, dtype=np.float32
                        )
                    else:
                        ar_ltci_df = getattr(ar_ltci_var, "defined_for", None)
                        ar_ltci_df_mask = None
                        ar_ltci_skip = False
                        if ar_ltci_df is not None:
                            ar_ltci_df_mask = (
                                ar_ltci_sim.calculate(
                                    ar_ltci_df, period, map_to="person"
                                )
                                > 0
                            )
                            if not np.any(ar_ltci_df_mask & (~ar_ltci_exp_mask)):
                                ar_ltci_skip = True
                        if ar_ltci_skip:
                            ar_ltci_fb = np.full(
                                ar_ltci_val.shape, ar_ltci_default, dtype=np.float32
                            )
                        else:
                            from policyengine_core.simulations.simulation import (
                                _formula_simulation,
                            )

                            _ltci_tok = _formula_simulation.set(ar_ltci_sim)
                            try:
                                _ltci_raw_fb = ar_ltci_sim._run_formula(
                                    ar_ltci_var, person, period
                                )
                            finally:
                                _formula_simulation.reset(_ltci_tok)
                            if _ltci_raw_fb is None:
                                _ltci_raw_fb = np.full(
                                    ar_ltci_val.shape, ar_ltci_default, dtype=np.float32
                                )
                            if ar_ltci_df_mask is not None:
                                _ltci_raw_fb = np.where(
                                    ar_ltci_df_mask, _ltci_raw_fb, ar_ltci_default
                                )
                            ar_ltci_fb = np.asarray(
                                ar_ltci_sim._cast_formula_result(
                                    _ltci_raw_fb, ar_ltci_var
                                ),
                                dtype=np.float32,
                            )
                    ar_ltci_val = where(ar_ltci_exp_mask, ar_ltci_val, ar_ltci_fb)
                else:
                    ar_ltci_val = where(ar_ltci_exp_mask, ar_ltci_val, np.float32(0.0))
    ar_ltci_raw = _recover_cents(
        max_(ar_ltci_val if ar_ltci_has_period else np.zeros_like(ar_ltci_val), 0)
    )
    ar_other_excluded_raw = _recover_cents(
        max_(person("ar_medicaid_ltss_excluded_income", period), 0)
    )
    ia_ltci_reimb_raw = _recover_cents(
        max_(
            person("ia_medicaid_ltss_qualifying_ltci_reimbursements", period),
            0,
        )
    )
    ia_ltci_gross_raw = _recover_cents(
        max_(person("medicaid_ltss_long_term_care_insurance_income", period), 0)
    )
    ia_bn = getattr(person.simulation, "branch_name", "default")
    ia_gross_u_h = (
        person.get_holder("medicaid_ltss_gross_unearned_income")
        if getattr(person, "simulation", None) is not None
        else None
    )
    ia_direct_gross_u = ia_gross_u_h is not None and period in set(
        ia_gross_u_h.get_input_periods(branch_name=ia_bn)
    )
    ia_gross_u_reformed = not _is_unmodified_baseline(
        "medicaid_ltss_gross_unearned_income", period
    )
    ia_qit_u_h = (
        person.get_holder("medicaid_ltss_qit_adjusted_unearned_income")
        if getattr(person, "simulation", None) is not None
        else None
    )
    ia_direct_qit_u = ia_qit_u_h is not None and period in set(
        ia_qit_u_h.get_input_periods(branch_name=ia_bn)
    )
    ia_qit_u_reformed = not _is_unmodified_baseline(
        "medicaid_ltss_qit_adjusted_unearned_income", period
    )
    ia_has_monthly_unearned = (
        (not ia_qit_u_reformed)
        & (not ia_direct_qit_u)
        & (
            ia_direct_gross_u
            | (
                (not ia_gross_u_reformed)
                & (person("medicaid_ltss_reported_gross_unearned_income", period) >= 0)
            )
        )
    )
    ia_ltci_reimb_eligible = where(
        ia_has_monthly_unearned,
        np.minimum(ia_ltci_reimb_raw, ia_ltci_gross_raw),
        0.0,
    )
    ar_ltci_excluded = where(
        state == states.AR,
        np.minimum(
            ar_ltci_raw + ar_other_excluded_raw,
            np.maximum(unearned - va_aa_excluded - in_ssi_excluded, 0.0),
        ),
        where(
            state == states.IA,
            np.minimum(
                ia_ltci_reimb_eligible,
                np.maximum(unearned - va_aa_excluded - in_ssi_excluded, 0.0),
            ),
            0.0,
        ),
    )
    federal_non_income_raw32 = max_(
        person("medicaid_ltss_excluded_non_income", period), 0
    )
    federal_non_income_res = person(
        "medicaid_ltss_excluded_non_income_precision_residual", period
    )
    federal_non_income_raw = np.where(
        federal_non_income_res != 0,
        np.maximum(
            np.asarray(federal_non_income_raw32, dtype=np.float32).astype(np.float64)
            + np.asarray(federal_non_income_res, dtype=np.float32).astype(np.float64),
            0.0,
        ),
        _recover_cents(federal_non_income_raw32),
    )
    federal_non_income_state = (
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
        | (state == states.LA)
        | (state == states.WV)
        | (state == states.MD)
        | (state == states.NC)
        | (state == states.KS)
        | (state == states.NE)
        | (state == states.MA)
        | (state == states.MN)
        | (state == states.MO)
        | (state == states.CT)
        | (state == states.IL)
        | (state == states.ME)
        | (state == states.NH)
        | (state == states.VT)
        | (state == states.HI)
        | (state == states.DC)
    )
    sc_avg_fed_non_inc_raw = _recover_cents(
        max_(
            person("sc_medicaid_ltss_continuing_averaged_excluded_non_income", period),
            0,
        )
    )
    federal_non_income_excluded = where(
        sc_use_avg,
        np.minimum(
            sc_avg_fed_non_inc_raw,
            np.maximum(sc_avg_raw - va_aa_excluded, 0.0),
        ),
        where(
            federal_non_income_state,
            np.minimum(
                federal_non_income_raw,
                np.maximum(
                    unearned - va_aa_excluded - in_ssi_excluded - ar_ltci_excluded,
                    0.0,
                ),
            ),
            0.0,
        ),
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
    # Arizona ALTCS (§ 1115 demonstration; A.A.C. R9-28-408(B)(1); AHCCCS
    # Policy 606.KK) excludes interest and dividends from gross income and
    # adds back countable Income-Only Trust disbursements paid to the
    # beneficiary or for food/shelter (A.R.S. § 36-2934.01(D)).
    # Month-scope reported monthly interest/dividend inputs in AZ so a
    # prior-month (e.g. June) investment receipt never carries forward to
    # reduce a later month's (e.g. July) pension budget.
    az_rep_interest = _b4_month_scoped_reported(
        "medicaid_ltss_reported_interest_income",
        person("medicaid_ltss_reported_interest_income", period),
    )
    az_rep_dividend = _b4_month_scoped_reported(
        "medicaid_ltss_reported_dividend_income",
        person("medicaid_ltss_reported_dividend_income", period),
    )
    az_interest_raw = _recover_cents_az(
        max_(
            _month_scoped_batch3(
                "medicaid_ltss_interest_income",
                person("medicaid_ltss_interest_income", period),
            ),
            0,
        )
    )
    az_dividend_raw = _recover_cents_az(
        max_(
            _month_scoped_batch3(
                "medicaid_ltss_dividend_income",
                person("medicaid_ltss_dividend_income", period),
            ),
            0,
        )
    )
    if np.any(state == states.AZ):
        _int_ret_none = _ltss_formula_returned_none(
            getattr(person, "simulation", None), _int_h_b4, period
        )
        _div_ret_none = _ltss_formula_returned_none(
            getattr(person, "simulation", None), _div_h_b4, period
        )
        if (not direct_interest_override) or _int_ret_none:
            az_ann_int = _recover_cents_az(
                max_(person("interest_income", period.this_year) / MONTHS_IN_YEAR, 0)
            )
            az_scoped_int = where(
                az_rep_interest == -1,
                where(reported_unearned_eff == -1, az_ann_int, 0.0),
                _recover_cents_az(np.maximum(az_rep_interest, 0.0)),
            )
            az_interest_raw = where(state == states.AZ, az_scoped_int, az_interest_raw)
        if (not direct_dividend_override) or _div_ret_none:
            az_ann_div = _recover_cents_az(
                max_(person("dividend_income", period.this_year) / MONTHS_IN_YEAR, 0)
            )
            az_scoped_div = where(
                az_rep_dividend == -1,
                where(reported_unearned_eff == -1, az_ann_div, 0.0),
                _recover_cents_az(np.maximum(az_rep_dividend, 0.0)),
            )
            az_dividend_raw = where(state == states.AZ, az_scoped_div, az_dividend_raw)
    # If gross unearned income was directly overridden (without an explicit
    # monthly interest/dividend report or override) or the annual stream was
    # removed from SSI unearned sources, do not deduct annual interest or
    # dividends that were never included in gross unearned income.
    _has_az_state = False
    if np.any(state == states.AZ):
        _has_az_state = True
    az_has_direct_u_ov = (
        person("medicaid_ltss_gross_unearned_income_override", period) >= 0
    )
    az_skip_annual_interest = (
        (az_rep_interest == -1)
        & ((not direct_interest_override) or (_has_az_state and _int_ret_none))
        & (
            direct_unearned_override
            | az_has_direct_u_ov
            | ssi_u_opaque_row
            | (not interest_in_ssi_sources)
        )
    )
    az_skip_annual_dividend = (
        (az_rep_dividend == -1)
        & ((not direct_dividend_override) or (_has_az_state and _div_ret_none))
        & (
            direct_unearned_override
            | az_has_direct_u_ov
            | ssi_u_opaque_row
            | (not dividend_in_ssi_sources)
        )
    )
    az_interest_raw = where(
        (state == states.AZ) & az_skip_annual_interest, 0.0, az_interest_raw
    )
    az_dividend_raw = where(
        (state == states.AZ) & az_skip_annual_dividend, 0.0, az_dividend_raw
    )

    def _eval_az_leaf_with_paths(src_name):
        chains = expanded_source_paths.get(src_name, ())
        if not chains:
            return np.zeros(n_people, dtype=np.float64)
        src_obj = tbs_vars.get(src_name)
        is_monthly_leaf = getattr(src_obj, "definition_period", None) == MONTH
        if is_monthly_leaf:
            from policyengine_core.periods import period as pe_period

            yr_num = year.start.year
            base_val_12 = np.zeros((12, n_people), dtype=np.float64)
            for m in range(1, 13):
                m_period = pe_period(f"{yr_num}-{m:02d}")
                base_val_12[m - 1] = np.maximum(
                    _recover_cents_az(person(src_name, m_period)), 0.0
                )
        else:
            base_val = np.maximum(
                _exact_annual_64(src_name, recover_fn=_recover_cents_az), 0.0
            )
            base_val_12 = np.broadcast_to(base_val[None, :], (12, n_people))
        tot = np.zeros(n_people, dtype=np.float64)
        for chain in chains:
            # Evaluate bottom-up (innermost leaf -> outermost wrapper) so
            # person-level masks apply before group-entity aggregation and
            # group-level masks apply at the group wrapper level.
            val_12 = base_val_12.copy()
            cur_ent = "person"
            for ent_key, step_months in reversed(chain):
                if ent_key != cur_ent:
                    if ent_key == "person":
                        cur_ent = "person"
                    else:
                        grp = getattr(person, ent_key)
                        scale = (
                            np.maximum(
                                np.asarray(
                                    getattr(person, cur_ent).nb_persons(),
                                    dtype=np.float64,
                                ),
                                1.0,
                            )
                            if cur_ent != "person"
                            else 1.0
                        )
                        for m in range(12):
                            val_12[m] = np.asarray(
                                grp.sum(val_12[m] / scale), dtype=np.float64
                            )
                        cur_ent = ent_key
                val_12 = np.where(step_months, val_12, 0.0)
            tot = tot + (val_12.sum(axis=0) if is_monthly_leaf else val_12.mean(axis=0))
        return tot

    if interest_in_ssi_sources and np.any((state == states.AZ) & used_annual_interest):
        az_int_total = (
            _eval_az_leaf_with_paths("interest_income")
            + _eval_az_leaf_with_paths("taxable_interest_income")
            + _eval_az_leaf_with_paths("tax_exempt_interest_income")
        )
        az_interest_raw = where(
            (state == states.AZ) & used_annual_interest,
            np.maximum(az_int_total / float(MONTHS_IN_YEAR), 0.0),
            az_interest_raw,
        )
    if dividend_in_ssi_sources and np.any((state == states.AZ) & used_annual_dividend):
        az_div_total = (
            _eval_az_leaf_with_paths("dividend_income")
            + _eval_az_leaf_with_paths("ordinary_dividend_income")
            + _eval_az_leaf_with_paths("qualified_dividend_income")
            + _eval_az_leaf_with_paths("non_qualified_dividend_income")
        )
        az_dividend_raw = where(
            (state == states.AZ) & used_annual_dividend,
            np.maximum(az_div_total / float(MONTHS_IN_YEAR), 0.0),
            az_dividend_raw,
        )
    # 42 U.S.C. § 1382a(b)(16) & (b)(23), 42 U.S.C. § 1382b(a) & (d)(1),
    # 20 CFR § 416.1124(c)(15), and SSA POMS SI 01130.600 (incorporated by
    # A.A.C. R9-28-408(B), governing over AHCCCS EPM 606.KK under statute-first
    # conflict us-az:medicaid-ltss-burial-space-agreement-interest-exclusion):
    # interest from countable resources (§ 1382a(b)(23)(A)) and separately
    # designated burial funds (§ 1382b(d)(1) / § 1382a(b)(23)(B)) is excluded
    # even if paid out, whereas interest paid out (not left to accumulate) from
    # an excluded burial-space purchase agreement (§ 1382b(a)(2)(B)) AND
    # interest/dividends on other § 1382b(a) excluded resources (such as
    # retained retroactive Title II/SSI benefits under § 1382b(a)(7)) are
    # outside § 1382a(b)(23) and remain countable unearned income.
    az_burial_paid_out = _recover_cents_az(
        max_(
            person("az_medicaid_ltss_burial_space_agreement_paid_out_interest", period),
            0,
        )
    )
    az_excl_res_countable_int = _recover_cents_az(
        max_(
            person("az_medicaid_ltss_excluded_resource_countable_interest", period),
            0,
        )
    )
    az_interest_div_raw = np.maximum(
        np.maximum(az_interest_raw - az_burial_paid_out, 0.0)
        + az_dividend_raw
        - az_excl_res_countable_int,
        0.0,
    )
    az_interest_div_excluded = where(
        state == states.AZ,
        np.minimum(az_interest_div_raw, np.maximum(unearned - va_aa_excluded, 0.0)),
        0.0,
    )
    az_trust_distributions = where(
        state == states.AZ,
        _recover_cents_az(
            max_(
                person(
                    "az_medicaid_ltss_income_only_trust_countable_distributions",
                    period,
                ),
                0,
            )
        ),
        0.0,
    )
    # Perform the subtraction in float64 on ULP-recovered cent inputs so
    # large gross + exclusion pairs preserve exact cent values while
    # leaving sub-cent synthetic floats untouched and allowing state
    # exclusions (such as Florida's) to offset earned or unearned income.
    # Note: Tennessee follows federal statute-first 42 USC 1396b(f)(4)(C),
    # 20 CFR 416.1123(b)(2), and approved SPA TN-25-0007 pp. 44-45 (eff. July 1, 2025, superseding TN-21-0010; gross
    # income includes tax withholding; see
    # us-tn:medicaid-ltss-mandatory-withholding-above-federal-cap).
    # Alaska (7 AAC 40.320(a)(7); 20 CFR 416.1123(b)(3); Alaska OAH
    # Decision rec=7312) excludes ordinary and necessary expenses incurred
    # in getting or receiving unearned income, strictly capped at the
    # countable (post-QIT, post-exclusion) portion of the specific related
    # unearned payment so expenses never offset unrelated income such as a
    # pension (POMS SI 00830.100).
    ak_collection_raw = _recover_cents(
        max_(
            person("ak_medicaid_ltss_unearned_income_collection_expenses", period),
            0,
        )
    )
    ak_related_payment_raw = _recover_cents(
        max_(
            person(
                "ak_medicaid_ltss_unearned_income_subject_to_collection_expenses",
                period,
            ),
            0,
        )
    )
    ak_qit_unearned_excluded = np.maximum(
        gross_unearned_f64 - unearned,
        0.0,
    )
    ak_other_unearned_exclusions = (
        ak_qit_unearned_excluded + va_aa_excluded + federal_non_income_excluded
    )
    ak_related_excluded_input = _recover_cents(
        person(
            "ak_medicaid_ltss_collection_expense_income_excluded_or_in_qit",
            period,
        )
    )
    ak_related_overlap = where(
        ak_related_excluded_input >= 0.0,
        ak_related_excluded_input,
        ak_other_unearned_exclusions,
    )
    ak_countable_related_payment = np.maximum(
        ak_related_payment_raw - ak_related_overlap, 0.0
    )
    ak_remaining_unearned = np.maximum(
        unearned - va_aa_excluded - federal_non_income_excluded, 0.0
    )
    ak_collection_cap = np.minimum(ak_countable_related_payment, ak_remaining_unearned)
    ak_collection_excluded = where(
        state == states.AK,
        np.minimum(ak_collection_raw, ak_collection_cap),
        0.0,
    )
    # South Dakota (ARSD 67:46:05:33.01), Alaska (7 AAC 100.606(c)),
    # Iowa (441 IAC 75.24(3)(b)), Nevada (NV MAM F-530), and South Carolina
    # (42 USC 1396p(d)(4)(B); SC MPPM 304.19.10) count monthly non-exempt
    # QIT/Miller Trust distributions paid to or for the beneficiary as income
    # independently of that month's trust deposits.
    sd_ak_qit_distributions = where(
        (state == states.SD)
        | (state == states.AK)
        | (state == states.IA)
        | (state == states.NV)
        | (state == states.SC)
        | (state == states.WY),
        _recover_cents(
            max_(
                person("medicaid_ltss_qit_countable_distributions", period),
                0,
            )
        ),
        0.0,
    )
    sc_qit_dep = np.minimum(
        np.maximum(
            _recover_cents(
                max_(
                    person("medicaid_ltss_unearned_income_deposited_to_qit", period),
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
        )
        + np.maximum(
            _recover_cents(
                max_(person("medicaid_ltss_earned_income_deposited_to_qit", period), 0)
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
        sc_avg_raw,
    )
    sc_hosp_no_qit = (
        (state == states.SC)
        & ltss_is_hospital_inpatient_at(person, period, parameters)
        & person("sc_medicaid_ltss_is_acute_care_only_hospital_stay", period)
    )
    effective_gross = where(
        sc_use_avg,
        where(sc_hosp_no_qit, sc_avg_raw, np.maximum(sc_avg_raw - sc_qit_dep, 0.0)),
        gross,
    )
    ia_mait_invalid = (state == states.IA) & person(
        "ia_medicaid_ltss_mait_invalid", period
    )
    ia_retained_earnings = where(
        state == states.IA,
        _recover_cents(
            max_(person("ia_medicaid_ltss_mait_retained_trust_earnings", period), 0)
        ),
        0.0,
    )
    ia_current_dist_earnings = where(
        state == states.IA,
        _recover_cents(
            max_(
                person(
                    "ia_medicaid_ltss_mait_current_month_distributed_earnings",
                    period,
                ),
                0,
            )
        ),
        0.0,
    )
    ia_total_qit_dep = np.maximum(
        _recover_cents(
            max_(person("medicaid_ltss_unearned_income_deposited_to_qit", period), 0)
        )
        - _recover_cents(
            max_(
                person("medicaid_ltss_exempt_unearned_income_deposited_to_qit", period),
                0,
            )
        ),
        0.0,
    ) + np.maximum(
        _recover_cents(
            max_(person("medicaid_ltss_earned_income_deposited_to_qit", period), 0)
        )
        - _recover_cents(
            max_(
                person("medicaid_ltss_exempt_earned_income_deposited_to_qit", period),
                0,
            )
        ),
        0.0,
    )
    ia_direct_medical_earnings = where(
        state == states.IA,
        _recover_cents(
            max_(
                person("ia_medicaid_ltss_mait_direct_medical_earnings", period),
                0,
            )
        ),
        0.0,
    )
    ia_invalid_retained = where(
        ia_mait_invalid, ia_retained_earnings + ia_direct_medical_earnings, 0.0
    )
    ia_current_trust_receipts = (
        ia_total_qit_dep
        + ia_retained_earnings
        + ia_direct_medical_earnings
        + ia_current_dist_earnings
    )
    ia_trustee_fee_raw = where(
        ia_mait_invalid,
        _recover_cents(
            max_(person("ia_medicaid_ltss_mait_trustee_expense", period), 0)
        ),
        0.0,
    )
    ia_court_auth_fee = where(
        ia_mait_invalid,
        _recover_cents(
            max_(
                person(
                    "ia_medicaid_ltss_mait_court_authorized_trustee_expense",
                    period,
                ),
                0,
            )
        ),
        0.0,
    )
    ia_trustee_expense_cap = float(
        parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.ia.mait.trustee_expense_limit
    )
    ia_authorized_fee_reduction = where(
        ia_mait_invalid,
        np.minimum(
            np.maximum(
                np.minimum(ia_trustee_fee_raw, ia_trustee_expense_cap),
                ia_court_auth_fee,
            ),
            ia_current_trust_receipts,
        ),
        0.0,
    )
    nv_svh_va_pension_raw = _recover_cents(
        max_(
            person("nv_medicaid_ltss_state_veterans_home_va_pension", period),
            0,
        )
    )
    nv_svh_overlap_raw = np.asarray(
        person(
            "nv_medicaid_ltss_state_veterans_home_va_pension_overlapping_exclusions",
            period,
        ),
        dtype=np.float64,
    )
    nv_svh_other_federal_exclusions = va_aa_excluded + federal_non_income_excluded
    nv_svh_overlap = where(
        nv_svh_overlap_raw >= 0.0,
        np.minimum(
            _recover_cents(np.maximum(nv_svh_overlap_raw, 0.0)),
            nv_svh_other_federal_exclusions,
        ),
        nv_svh_other_federal_exclusions,
    )
    nv_svh_eligible = (
        (state == states.NV)
        & (person.marital_unit.nb_persons() == 1)
        & ~person("medicaid_ltss_has_community_spouse", period)
        & (
            ~person("medicaid_ltss_is_initial_eligibility_determination", period)
            | person("medicaid_ltss_has_prior_state_plan_medicaid_eligibility", period)
        )
    )
    svh_va_floor = float(
        parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.federal.state_veterans_home_va_pension_floor
    )
    nv_svh_excess_over_floor = np.maximum(nv_svh_va_pension_raw - svh_va_floor, 0.0)
    nv_svh_va_pension_excluded = where(
        nv_svh_eligible,
        np.minimum(
            np.maximum(nv_svh_excess_over_floor - nv_svh_overlap, 0.0),
            np.maximum(
                unearned
                - va_aa_excluded
                - in_ssi_excluded
                - ar_ltci_excluded
                - federal_non_income_excluded,
                0.0,
            ),
        ),
        0.0,
    )
    ri_va_reduced_pen_excluded = where(
        state == states.RI,
        _recover_cents(max_(person("ri_medicaid_ltss_reduced_va_pension", period), 0)),
        0.0,
    )
    base_after_exclusions = np.maximum(
        effective_gross
        - washington_excluded
        - texas_excluded
        - florida_excluded
        - colorado_excluded
        - oregon_excluded
        - va_aa_excluded
        - in_ssi_excluded
        - ar_ltci_excluded
        - federal_non_income_excluded
        - ri_va_reduced_pen_excluded
        - in_ltci_excluded
        - nv_svh_va_pension_excluded
        - az_interest_div_excluded
        - ak_collection_excluded,
        0.0,
    )
    non_de_budget = (
        np.maximum(
            base_after_exclusions
            + ia_invalid_retained
            + ia_current_dist_earnings
            - ia_authorized_fee_reduction,
            0.0,
        )
        + az_trust_distributions
        + sd_ak_qit_distributions
    )
    # Community-property initial-eligibility income attribution (activates
    # only when spouse community income is explicitly supplied >= 0;
    # default -1 fails closed to federal name-on-the-check attribution):
    # - Idaho (IDAPA 16.03.05.761, .763-.766 & .872.02): married individual-
    #   budget applicant (community spouse or spouse institutionalized
    #   elsewhere); name-on-check first, fallback to 50% combined pre-QIT
    #   community income + separate income minus valid Miller Trust deposit;
    #   two institutionalized spouses in the same marital unit share the CP
    #   method under § 761 if either invokes it.
    # - Arizona (A.A.C. R9-28-410(C)(3); AHCCCS EPM Example E610B): 50%
    #   combined community-property gross budget first; fall back to
    #   name-on-the-check only if half-combined exceeds 300% FBR.
    # - New Mexico (NMAC § 8.281.500.17(E); Approved SPA Supplement 8a):
    #   split actual married pre-QIT community income (earned + unearned,
    #   excluding substantiated separate income) 50/50, then deduct any
    #   valid Income Diversion Trust deposit, when lower than name-on-check.
    has_cs = person("medicaid_ltss_has_community_spouse", period)
    two_spouse_unit = person.marital_unit.nb_persons() == 2
    married_individual = has_cs | two_spouse_unit
    p_fin = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
    ssi_fbr = parameters(period).gov.ssa.ssi.amount.individual
    id_sil_default = round(float(ssi_fbr * p_fin.id.special_income_limit.rate), 2)
    az_sil_default = round(float(ssi_fbr * p_fin.az.special_income_limit.rate), 2)
    nv_sil_default = round(float(ssi_fbr * p_fin.nv.special_income_limit.rate), 2)
    id_sil_direct = _has_direct_input("medicaid_ltss_special_income_limit", period)
    # Check whether medicaid_ltss_special_income_limit has an actual formula or
    # structural reform (not merely default_value/defined_for metadata) so
    # composing metadata-only reforms on both income and SIL never triggers a
    # CycleError in mixed ID+DE or AZ+DE simulations.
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
    sil_overridden = id_sil_direct or id_sil_structural_reform
    if (
        (not sil_overridden)
        and id_sil_defined_for is not None
        and np.any((state == states.ID) | (state == states.AZ) | (state == states.NV))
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
        az_sil_effective_default = np.where(
            _df_mask, az_sil_default, max(id_sil_default_meta, 0.0)
        )
        nv_sil_effective_default = np.where(
            _df_mask, nv_sil_default, max(id_sil_default_meta, 0.0)
        )
    else:
        id_sil_effective_default = id_sil_default
        az_sil_effective_default = az_sil_default
        nv_sil_effective_default = nv_sil_default
    if np.any((state == states.ID) | (state == states.AZ) | (state == states.NV)) and (
        not np.any(state == states.DE) or sil_overridden
    ):
        sil_var = _recover_cents(person("medicaid_ltss_special_income_limit", period))
        id_sil = (
            np.maximum(sil_var, 0.0)
            if sil_overridden
            else where(sil_var > 0.0, sil_var, id_sil_effective_default)
        )
        az_sil = (
            np.maximum(sil_var, 0.0)
            if sil_overridden
            else where(sil_var > 0.0, sil_var, az_sil_effective_default)
        )
        nv_sil = (
            np.maximum(sil_var, 0.0)
            if sil_overridden
            else where(sil_var > 0.0, sil_var, nv_sil_effective_default)
        )
    else:
        id_sil = id_sil_effective_default
        az_sil = az_sil_effective_default
        nv_sil = nv_sil_effective_default
        if np.any((state == states.ID) | (state == states.AZ) | (state == states.NV)):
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
    cs_income_raw = _recover_cents(
        person("medicaid_ltss_community_spouse_countable_income", period)
    )
    has_cs_income = cs_income_raw >= 0.0
    cs_income = np.maximum(cs_income_raw, 0.0)
    pre_qit_gross = gross_earned_f64 + gross_unearned_f64
    qit_excluded = np.maximum(pre_qit_gross - gross, 0.0)
    pre_qit_countable = np.maximum(
        pre_qit_gross - va_aa_excluded - federal_non_income_excluded, 0.0
    )
    applicant_separate = np.minimum(
        _recover_cents(
            max_(person("medicaid_ltss_applicant_separate_income", period), 0)
        ),
        pre_qit_countable,
    )
    community_applicant = np.maximum(pre_qit_countable - applicant_separate, 0.0)
    cp_share = (community_applicant + cs_income) / 2.0 + applicant_separate
    cp_post_qit = np.maximum(cp_share - qit_excluded, 0.0)
    # IDAPA 16.03.05.761: when both spouses in a two-spouse marital unit
    # are institutionalized (neither has a community spouse) and one
    # institutional spouse elects the CP method because it lowers an
    # over-cap name-on-check budget, both institutional spouses must use
    # the shared CP method rather than mixing CP and name-on-check. If
    # the second spouse omitted the reciprocal spouse-income input (-1),
    # infer their spouse's community income from the marital unit.
    setting = ltss_setting_at(person, period)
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
    if np.any(state == states.ID):
        try:
            id_abd = person("is_ssi_aged_blind_disabled", period.this_year)
        except AttributeError:
            id_abd = (
                person("is_ssi_aged", period.this_year)
                | person("is_blind", period.this_year)
                | person("meets_ssi_disability_criteria", period.this_year)
            )
            _sh = getattr(person.simulation, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_store(
                    "is_ssi_aged_blind_disabled",
                    period.this_year,
                    next_sequence_number(),
                )
        id_institutional = (
            (setting == setting.possible_values.INSTITUTIONAL)
            & (waiver == waiver.possible_values.NONE)
            & id_abd
            & ~_month_scoped_batch3(
                "medicaid_ltss_is_hospital_inpatient",
                ltss_is_hospital_inpatient_at(person, period, parameters),
            )
            & (id_au_size == 1)
        )
    else:
        id_institutional = np.zeros(person.count, dtype=bool)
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
        ~has_cs
        & two_spouse_unit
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
    id_cp_helps = np.round(cp_post_qit, 6) < np.round(non_de_budget, 6)
    id_explicit_cp = person.marital_unit(
        "id_medicaid_ltss_elects_community_property_method", period
    )
    id_inferred_spouse_community = np.maximum(
        person.marital_unit.sum(community_applicant) - community_applicant,
        0.0,
    )
    id_effective_cs_income = where(
        has_cs_income, cs_income, id_inferred_spouse_community
    )
    id_shared_cp_budget = np.maximum(
        (community_applicant + id_effective_cs_income) / 2.0
        + applicant_separate
        - qit_excluded,
        0.0,
    )
    # IDAPA 16.03.05.761-.767: for a non-FSI two-spouse couple without an
    # explicit election, only auto-apply the shared CP method when it makes
    # strictly more institutionalized spouses BOTH income- and resource-
    # eligible than the SSI method, and apply the chosen method uniformly
    # to both income and resources (never mixing CP income with SSI resources).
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
    id_resources64 = np.where(
        id_res_cents >= 0, id_res_cents.astype(np.float64) / 100.0, id_resources64
    )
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
            (has_cs_income & id_over_sil & id_cp_helps)
            | ((has_cs_income | id_both_inst) & id_over_res & id_cp_res_helps)
        )
    )
    id_auto_shared_cp = person.marital_unit.any(id_cp_elects) & (
        id_cp_eligible_count > id_fsi_eligible_count
    )
    id_shared_cp_unit = (
        (state == states.ID)
        & id_institutional
        & ~has_cs
        & ~id_non_fsi_ssi_mandatory
        & two_spouse_unit
        & (id_auto_shared_cp | id_explicit_cp)
    )
    non_de_budget = where(
        id_shared_cp_unit,
        id_shared_cp_budget,
        where(
            (state == states.ID)
            & married_individual
            & ~has_cs
            & ~id_non_fsi_ssi_mandatory
            & has_cs_income
            & id_explicit_cp,
            cp_post_qit,
            where(
                (state == states.ID)
                & has_cs
                & ~id_non_fsi_ssi_mandatory
                & has_cs_income
                & id_over_sil,
                np.minimum(non_de_budget, cp_post_qit),
                non_de_budget,
            ),
        ),
    )
    az_half_combined = (non_de_budget + cs_income) / 2.0
    non_de_budget = where(
        (state == states.AZ) & has_cs & has_cs_income,
        where(
            np.round(az_half_combined, 6) <= az_sil,
            az_half_combined,
            non_de_budget,
        ),
        non_de_budget,
    )
    nm_married_individual = married_individual | person(
        "nm_medicaid_ltss_is_married", period
    )
    non_de_budget = where(
        (state == states.NM) & nm_married_individual & has_cs_income,
        np.minimum(non_de_budget, cp_post_qit),
        non_de_budget,
    )
    nv_living_apart = married_individual & (
        has_cs
        | person.marital_unit(
            "nv_medicaid_ltss_spouses_living_apart_due_to_institutionalization",
            period,
        )
    )
    nv_spouse_made_available = where(
        state == states.NV,
        _recover_cents(
            max_(person("nv_medicaid_ltss_spouse_income_made_available", period), 0)
        ),
        0.0,
    )
    nv_raw_separate = where(
        state == states.NV,
        _recover_cents(
            max_(person("medicaid_ltss_applicant_separate_income", period), 0)
        ),
        0.0,
    )
    nv_unearned_qit_dep = where(
        state == states.NV,
        np.minimum(
            np.maximum(
                _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_unearned_income_deposited_to_qit",
                            period,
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
            _recover_cents(
                max_(person("medicaid_ltss_gross_unearned_income", period), 0)
            ),
        ),
        0.0,
    )
    nv_earned_qit_dep = where(
        state == states.NV,
        np.minimum(
            np.maximum(
                _recover_cents(
                    max_(
                        person("medicaid_ltss_earned_income_deposited_to_qit", period),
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
            _recover_cents(
                max_(person("medicaid_ltss_gross_earned_income", period), 0)
            ),
        ),
        0.0,
    )
    nv_valid_qit_dep = nv_unearned_qit_dep + nv_earned_qit_dep
    nv_sep_qit_dist_raw = _recover_cents(
        person(
            "nv_medicaid_ltss_separate_qit_countable_distributions",
            period,
        )
    )
    nv_sep_qit_dist = where(
        nv_sep_qit_dist_raw >= 0,
        np.minimum(
            nv_sep_qit_dist_raw,
            np.minimum(nv_raw_separate, sd_ak_qit_distributions),
        ),
        np.minimum(nv_raw_separate, sd_ak_qit_distributions),
    )
    nv_non_withdrawal_separate = np.maximum(nv_raw_separate - nv_sep_qit_dist, 0.0)
    nv_explicit_sep_qit_raw = _recover_cents(
        person("nv_medicaid_ltss_separate_income_deposited_to_qit", period)
    )
    has_nv_explicit_sep_qit = nv_explicit_sep_qit_raw >= 0
    nv_explicit_sep_qit = where(
        (state == states.NV) & has_nv_explicit_sep_qit,
        np.minimum(
            np.maximum(nv_explicit_sep_qit_raw, 0.0),
            np.minimum(nv_valid_qit_dep, nv_non_withdrawal_separate),
        ),
        0.0,
    )
    nv_pre_qit_total = (
        np.maximum(non_de_budget - sd_ak_qit_distributions, 0.0) + nv_valid_qit_dep
    )
    nv_pre_qit_unearned_countable = (
        np.maximum(non_de_budget - sd_ak_qit_distributions - earned, 0.0)
        + nv_unearned_qit_dep
    )
    nv_pre_qit_earned_countable = earned + nv_earned_qit_dep
    nv_pre_qit_comm_total = np.maximum(
        nv_pre_qit_total - nv_non_withdrawal_separate, 0.0
    )
    nv_inferred_comm_unearned_qit = np.minimum(
        nv_unearned_qit_dep,
        np.minimum(nv_pre_qit_unearned_countable, nv_pre_qit_comm_total),
    )
    nv_inferred_comm_earned_qit = np.minimum(
        nv_earned_qit_dep,
        np.minimum(
            nv_pre_qit_earned_countable,
            np.maximum(nv_pre_qit_comm_total - nv_inferred_comm_unearned_qit, 0.0),
        ),
    )
    nv_inferred_comm_qit = nv_inferred_comm_unearned_qit + nv_inferred_comm_earned_qit
    nv_inferred_sep_qit = np.maximum(nv_valid_qit_dep - nv_inferred_comm_qit, 0.0)
    nv_sep_qit = where(
        has_nv_explicit_sep_qit, nv_explicit_sep_qit, nv_inferred_sep_qit
    )
    nv_separate = np.minimum(
        np.maximum(nv_raw_separate - nv_sep_qit, 0.0),
        non_de_budget,
    )
    nv_community = np.maximum(non_de_budget - nv_separate, 0.0)
    nv_name_on_check = non_de_budget + nv_spouse_made_available
    nv_equal_division = (
        nv_separate + (nv_community + cs_income) / 2.0 + nv_spouse_made_available
    )
    non_de_budget = where(
        state == states.NV,
        where(
            nv_living_apart & has_cs_income & (np.round(nv_name_on_check, 6) > nv_sil),
            np.minimum(nv_name_on_check, nv_equal_division),
            nv_name_on_check,
        ),
        non_de_budget,
    )
    result = where(
        state == states.DE,
        delaware_budget,
        non_de_budget,
    )
    ind_ov = person("medicaid_ltss_individual_countable_income_override", period)
    return (
        where(ind_ov >= 0, _recover_cents(ind_ov), result),
        id_shared_cp_unit,
    )
