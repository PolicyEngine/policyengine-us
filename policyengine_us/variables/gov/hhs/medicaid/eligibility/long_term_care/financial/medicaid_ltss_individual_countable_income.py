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
        "416.1123(b)(2), approved SPA TN-21-0010 p. 124, and Tenn. Comp. "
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
    direct_interest_override = _has_direct_input(
        "medicaid_ltss_interest_income", period
    ) or not _is_unmodified_baseline("medicaid_ltss_interest_income", period)
    direct_dividend_override = _has_direct_input(
        "medicaid_ltss_dividend_income", period
    ) or not _is_unmodified_baseline("medicaid_ltss_dividend_income", period)
    used_annual_earned = (
        person("medicaid_ltss_reported_gross_earned_income", period) == -1
    ) & (not direct_earned_override)
    used_annual_unearned = (
        person("medicaid_ltss_reported_gross_unearned_income", period) == -1
    ) & (not direct_unearned_override)
    ssi_u_overridden = _has_direct_input(
        "ssi_unearned_income", year
    ) or not _is_unmodified_baseline("ssi_unearned_income", year)
    # If a Reform overrides ssi_unearned_income solely via an explicit
    # `adds` list (without a custom formula, abolition, neutralization, or
    # direct input), inspect that active `adds` list so Arizona still
    # excludes interest/dividends explicitly included in the reformed
    # unearned base while skipping them when excluded (e.g. pension-only).
    ssi_u_obj = tbs_vars.get("ssi_unearned_income")
    ssi_u_abolished = False
    try:
        _ab = parameters(year).gov.abolitions
        ssi_u_abolished = "ssi_unearned_income" in _ab and bool(
            _ab["ssi_unearned_income"]
        )
    except Exception:
        pass
    ssi_u_end = getattr(ssi_u_obj, "end", None) if ssi_u_obj is not None else None
    ssi_u_ended = ssi_u_end is not None and str(ssi_u_end) < str(year.start)
    raw_ssi_u_adds = getattr(ssi_u_obj, "adds", None) if ssi_u_obj is not None else None
    resolved_ssi_u_adds = None
    if isinstance(raw_ssi_u_adds, (list, tuple)):
        resolved_ssi_u_adds = list(raw_ssi_u_adds)
    elif isinstance(raw_ssi_u_adds, str) and ssi_u_overridden:
        try:
            _p_adds = person.simulation.tax_benefit_system.parameters.get_child(
                raw_ssi_u_adds
            )(year)
            if isinstance(_p_adds, (list, tuple)):
                resolved_ssi_u_adds = list(_p_adds)
        except Exception:
            resolved_ssi_u_adds = None
    ssi_u_reformed_adds = (
        ssi_u_overridden
        and not _has_direct_input("ssi_unearned_income", year)
        and ssi_u_obj is not None
        and not getattr(ssi_u_obj, "is_neutralized", False)
        and not getattr(ssi_u_obj, "is_deleted", False)
        and not ssi_u_abolished
        and not ssi_u_ended
        and getattr(ssi_u_obj, "defined_for", None) is None
        and ssi_u_obj.get_formula(year) is None
        and resolved_ssi_u_adds is not None
        and not getattr(ssi_u_obj, "subtracts", None)
    )
    ssi_u_opaque = ssi_u_overridden and not ssi_u_reformed_adds
    need_unearned_sources = (
        not ssi_u_reformed_adds and not ssi_u_opaque and np.any(used_annual_unearned)
    )
    unearned_sources_list = (
        parameters(year).gov.ssa.ssi.income.sources.unearned
        if need_unearned_sources
        else ()
    )
    effective_unearned_sources = (
        resolved_ssi_u_adds if ssi_u_reformed_adds else unearned_sources_list
    )
    if "interest_income" in effective_unearned_sources:
        az_interest_sources = ["interest_income"]
    else:
        az_interest_sources = [
            s
            for s in ("taxable_interest_income", "tax_exempt_interest_income")
            if s in effective_unearned_sources
        ]
    if "dividend_income" in effective_unearned_sources:
        az_dividend_sources = ["dividend_income"]
    elif "ordinary_dividend_income" in effective_unearned_sources:
        az_dividend_sources = ["ordinary_dividend_income"]
    else:
        az_dividend_sources = [
            s
            for s in ("qualified_dividend_income", "non_qualified_dividend_income")
            if s in effective_unearned_sources
        ]
    interest_in_ssi_sources = bool(az_interest_sources)
    dividend_in_ssi_sources = bool(az_dividend_sources)
    used_annual_interest = (
        (person("medicaid_ltss_reported_interest_income", period) == -1)
        & (person("medicaid_ltss_reported_gross_unearned_income", period) == -1)
        & (not direct_interest_override)
        & (not direct_unearned_override)
        & (not ssi_u_opaque)
    )
    used_annual_dividend = (
        (person("medicaid_ltss_reported_dividend_income", period) == -1)
        & (person("medicaid_ltss_reported_gross_unearned_income", period) == -1)
        & (not direct_dividend_override)
        & (not direct_unearned_override)
        & (not ssi_u_opaque)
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
    gross_earned_f64 = _recover_cents(
        max_(person("medicaid_ltss_gross_earned_income", period), 0)
    )
    gross_unearned_f64 = _recover_cents(
        max_(person("medicaid_ltss_gross_unearned_income", period), 0)
    )
    # Preserve exact float64 annual/12 arithmetic before QIT subtraction
    # across all non-Delaware states so mixed annual earned + unearned
    # streams do not pick up dual float32 division rounding error.
    f64_annual_state = (state != states.DE) & (state != states.AZ)
    in_used_annual_earned = f64_annual_state & used_annual_earned
    in_used_annual_unearned = f64_annual_state & used_annual_unearned
    if np.any(in_used_annual_earned):
        earned_sources = parameters(year).gov.ssa.ssi.income.sources.earned
        all_earned_vars = all(source in tbs_vars for source in earned_sources)
        raw_earned_sum = np.zeros_like(earned, dtype=np.float64)
        in_earned_sum = np.zeros_like(earned, dtype=np.float64)
        tn_nm_earned_sum = np.zeros_like(earned, dtype=np.float64)
        has_tn_nm_earned = np.any(
            in_used_annual_earned
            & ((state == states.TN) | (state == states.NM) | (state == states.AK))
        )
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
            in_earned_sum = in_earned_sum + np.maximum(val, 0.0)
            tn_nm_earned_sum = tn_nm_earned_sum + val_tn_nm
        if "employment_income" in earned_sources:
            wages = np.maximum(_exact_annual_64("employment_income"), 0.0)
            pretax = np.maximum(
                _exact_annual_64("pre_tax_health_insurance_premiums"),
                0.0,
            )
            pretax_offset = np.minimum(wages, pretax)
            raw_earned_sum = raw_earned_sum - pretax_offset
            in_earned_sum = np.maximum(in_earned_sum - pretax_offset, 0.0)
            if has_tn_nm_earned:
                wages_tn_nm = np.maximum(
                    _exact_annual_64("employment_income", recover_fn=_recover_cents_az),
                    0.0,
                )
                pretax_tn_nm = np.maximum(
                    _exact_annual_64(
                        "pre_tax_health_insurance_premiums",
                        recover_fn=_recover_cents_az,
                    ),
                    0.0,
                )
                tn_nm_earned_sum = tn_nm_earned_sum - np.minimum(
                    wages_tn_nm, pretax_tn_nm
                )
        selected_earned_sum = where(
            state == states.IN,
            in_earned_sum,
            where(
                (state == states.TN) | (state == states.NM) | (state == states.AK),
                tn_nm_earned_sum,
                raw_earned_sum,
            ),
        )
        ssi_e_overridden = _has_direct_input(
            "ssi_earned_income", year
        ) or not _is_unmodified_baseline("ssi_earned_income", year)
        if all_earned_vars or ssi_e_overridden:
            try:
                ssi_e_val = where(
                    (state == states.TN) | (state == states.NM) | (state == states.AK),
                    _recover_cents_az(person("ssi_earned_income", year)),
                    _recover_cents(person("ssi_earned_income", year)),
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
            (ssi_e_val if ssi_e_overridden else selected_earned_sum)
            / float(MONTHS_IN_YEAR),
            0.0,
        )
        gross_earned_f64 = where(
            in_used_annual_earned, in_gross_earned, gross_earned_f64
        )
        in_e_dep = np.minimum(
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
            in_gross_earned,
        )
        e_covered = np.minimum(
            _recover_cents(
                max_(person("medicaid_ltss_qit_covered_earned_income", period), 0)
            ),
            in_gross_earned,
        )
        e_covered_dep = np.minimum(
            _recover_cents(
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
        hospital_no_qit = (
            (state == states.TN)
            | (
                (state == states.MS)
                & person("ms_medicaid_ltss_is_acute_care_only_hospital_stay", period)
            )
        ) & person("medicaid_ltss_is_hospital_inpatient", period)
        e_no_qit = (
            person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
            | person("or_medicaid_ltss_income_trust_invalid", period)
            | person("ok_medicaid_ltss_income_trust_invalid", period)
            | hospital_no_qit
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
        in_unearned_sum = np.zeros_like(unearned, dtype=np.float64)
        tn_nm_unearned_sum = np.zeros_like(unearned, dtype=np.float64)
        has_tn_nm = np.any(
            in_used_annual_unearned
            & ((state == states.TN) | (state == states.NM) | (state == states.AK))
        )
        if not ssi_u_overridden:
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
            (state == states.TN) | (state == states.NM) | (state == states.AK),
            tn_nm_unearned_sum,
            in_unearned_sum,
        )
        try:
            ssi_u_val = where(
                (state == states.TN) | (state == states.NM) | (state == states.AK),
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
            (ssi_u_val if ssi_u_overridden else selected_unearned_sum)
            / float(MONTHS_IN_YEAR),
            0.0,
        )
        gross_unearned_f64 = where(
            in_used_annual_unearned, in_gross_unearned, gross_unearned_f64
        )
        in_u_dep = np.minimum(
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
            in_gross_unearned,
        )
        u_covered = np.minimum(
            _recover_cents(
                max_(person("medicaid_ltss_qit_covered_unearned_income", period), 0)
            ),
            in_gross_unearned,
        )
        u_covered_dep = np.minimum(
            _recover_cents(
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
            | person("ok_medicaid_ltss_income_trust_invalid", period)
            | (
                (
                    (state == states.TN)
                    | (
                        (state == states.MS)
                        & person(
                            "ms_medicaid_ltss_is_acute_care_only_hospital_stay", period
                        )
                    )
                )
                & person("medicaid_ltss_is_hospital_inpatient", period)
            )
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
    if np.any((state == states.AZ) & used_annual_earned):
        earned_sources = parameters(year).gov.ssa.ssi.income.sources.earned
        az_all_earned_vars = all(source in tbs_vars for source in earned_sources)
        az_earned_sum = np.zeros_like(earned, dtype=np.float64)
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
            az_earned_sum = az_earned_sum + val
        if "employment_income" in earned_sources:
            az_wages = np.maximum(
                _exact_annual_64("employment_income", recover_fn=_recover_cents_az),
                0.0,
            )
            az_pretax = np.maximum(
                _exact_annual_64(
                    "pre_tax_health_insurance_premiums",
                    recover_fn=_recover_cents_az,
                ),
                0.0,
            )
            az_earned_sum = az_earned_sum - np.minimum(az_wages, az_pretax)
        ssi_e_overridden = _has_direct_input(
            "ssi_earned_income", year
        ) or not _is_unmodified_baseline("ssi_earned_income", year)
        if az_all_earned_vars or ssi_e_overridden:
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
        az_annual_earned = ssi_e_val if ssi_e_overridden else az_earned_sum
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
                        person("medicaid_ltss_earned_income_deposited_to_qit", period),
                        0,
                    )
                )
                - _recover_cents_az(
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
        if not ssi_u_opaque and az_all_unearned_supported:
            for source in effective_unearned_sources:
                if source in tbs_vars:
                    val = _exact_annual_64(source, recover_fn=_recover_cents_az)
                else:
                    val = np.full_like(
                        unearned,
                        float(
                            person.simulation.tax_benefit_system.parameters.get_child(
                                source
                            )(year)
                        ),
                        dtype=np.float64,
                    )
                az_unearned_sum = az_unearned_sum + np.maximum(val, 0.0)
        try:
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
            else az_unearned_sum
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
                        person(
                            "medicaid_ltss_unearned_income_deposited_to_qit", period
                        ),
                        0,
                    )
                )
                - _recover_cents_az(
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
        max_(person("medicaid_ltss_va_aid_and_attendance_income", period), 0)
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
    )
    va_aa_excluded = where(
        va_aa_state,
        np.minimum(
            va_aa_raw,
            np.maximum(unearned - oregon_excluded, 0.0),
        ),
        0.0,
    )
    in_ssi_raw = _recover_cents(max_(person("medicaid_ltss_ssi_income", period), 0))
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
                elif sp_m.unit != "month" and period in ar_ltci_periods:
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
                            ar_ltci_skip = not np.any(
                                ar_ltci_df_mask & (~ar_ltci_exp_mask)
                            )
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
    ar_ltci_excluded = where(
        state == states.AR,
        np.minimum(
            ar_ltci_raw + ar_other_excluded_raw,
            np.maximum(unearned - va_aa_excluded - in_ssi_excluded, 0.0),
        ),
        0.0,
    )
    federal_non_income_raw = _recover_cents(
        max_(person("medicaid_ltss_excluded_non_income", period), 0)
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
    )
    federal_non_income_excluded = where(
        federal_non_income_state,
        np.minimum(
            federal_non_income_raw,
            np.maximum(
                unearned - va_aa_excluded - in_ssi_excluded - ar_ltci_excluded,
                0.0,
            ),
        ),
        0.0,
    )
    in_ltci_raw = _recover_cents(
        max_(person("medicaid_ltss_long_term_care_insurance_income", period), 0)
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
    az_interest_raw = _recover_cents_az(
        max_(person("medicaid_ltss_interest_income", period), 0)
    )
    az_dividend_raw = _recover_cents_az(
        max_(person("medicaid_ltss_dividend_income", period), 0)
    )
    # If gross unearned income was directly overridden (without an explicit
    # monthly interest/dividend report or override) or the annual stream was
    # removed from SSI unearned sources, do not deduct annual interest or
    # dividends that were never included in gross unearned income.
    az_skip_annual_interest = (
        (person("medicaid_ltss_reported_interest_income", period) == -1)
        & (not direct_interest_override)
        & (direct_unearned_override | ssi_u_opaque | (not interest_in_ssi_sources))
    )
    az_skip_annual_dividend = (
        (person("medicaid_ltss_reported_dividend_income", period) == -1)
        & (not direct_dividend_override)
        & (direct_unearned_override | ssi_u_opaque | (not dividend_in_ssi_sources))
    )
    az_interest_raw = where(
        (state == states.AZ) & az_skip_annual_interest, 0.0, az_interest_raw
    )
    az_dividend_raw = where(
        (state == states.AZ) & az_skip_annual_dividend, 0.0, az_dividend_raw
    )
    if interest_in_ssi_sources and np.any((state == states.AZ) & used_annual_interest):
        az_int_total = np.zeros_like(az_interest_raw, dtype=np.float64)
        for src in az_interest_sources:
            az_int_total = az_int_total + np.maximum(
                _exact_annual_64(src, recover_fn=_recover_cents_az), 0.0
            )
        az_interest_raw = where(
            (state == states.AZ) & used_annual_interest,
            np.maximum(az_int_total / float(MONTHS_IN_YEAR), 0.0),
            az_interest_raw,
        )
    if dividend_in_ssi_sources and np.any((state == states.AZ) & used_annual_dividend):
        az_div_total = np.zeros_like(az_dividend_raw, dtype=np.float64)
        for src in az_dividend_sources:
            az_div_total = az_div_total + np.maximum(
                _exact_annual_64(src, recover_fn=_recover_cents_az), 0.0
            )
        az_dividend_raw = where(
            (state == states.AZ) & used_annual_dividend,
            np.maximum(az_div_total / float(MONTHS_IN_YEAR), 0.0),
            az_dividend_raw,
        )
    az_interest_div_raw = az_interest_raw + az_dividend_raw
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
    # 20 CFR 416.1123(b)(2), and approved SPA TN-21-0010 p. 124 (gross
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
    # South Dakota (ARSD 67:46:05:33.01) and Alaska (7 AAC 100.606(c))
    # count monthly QIT/Miller Trust distributions paid to or for the
    # beneficiary as income independently of that month's trust deposits.
    sd_ak_qit_distributions = where(
        (state == states.SD) | (state == states.AK),
        _recover_cents(
            max_(
                person("medicaid_ltss_qit_countable_distributions", period),
                0,
            )
        ),
        0.0,
    )
    non_de_budget = (
        np.maximum(
            gross
            - washington_excluded
            - texas_excluded
            - florida_excluded
            - colorado_excluded
            - oregon_excluded
            - va_aa_excluded
            - in_ssi_excluded
            - ar_ltci_excluded
            - federal_non_income_excluded
            - in_ltci_excluded
            - az_interest_div_excluded
            - ak_collection_excluded,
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
    sil_overridden = _has_direct_input(
        "medicaid_ltss_special_income_limit", period
    ) or not _is_unmodified_baseline("medicaid_ltss_special_income_limit", period)
    if np.any((state == states.ID) | (state == states.AZ)) and (
        not np.any(state == states.DE) or sil_overridden
    ):
        sil_var = _recover_cents(person("medicaid_ltss_special_income_limit", period))
        id_sil = (
            np.maximum(sil_var, 0.0)
            if sil_overridden
            else where(sil_var > 0.0, sil_var, id_sil_default)
        )
        az_sil = (
            np.maximum(sil_var, 0.0)
            if sil_overridden
            else where(sil_var > 0.0, sil_var, az_sil_default)
        )
    else:
        id_sil = id_sil_default
        az_sil = az_sil_default
        if np.any((state == states.ID) | (state == states.AZ)):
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
        & ~person("medicaid_ltss_is_hospital_inpatient", period)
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
        ~has_cs
        & two_spouse_unit
        & person.marital_unit.any(
            (person("medicaid_ltss_ssi_income", period) > 0)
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
    id_cp_resources64 = person.marital_unit.sum(id_resources64) / 2.0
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
    non_de_budget = where(
        (state == states.NM) & married_individual & has_cs_income,
        np.minimum(non_de_budget, cp_post_qit),
        non_de_budget,
    )
    return (
        where(
            state == states.DE,
            delaware_budget,
            non_de_budget,
        ),
        id_shared_cp_unit,
    )
