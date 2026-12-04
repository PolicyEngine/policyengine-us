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
        "Georgia, Indiana, and Idaho. In Idaho, because 42 USC "
        "1396r-5(b)(2) governs post-eligibility income attribution, a "
        "married institutional applicant budgeted as an individual "
        "(whether with a community spouse or a spouse institutionalized "
        "elsewhere) may use the community-property method under IDAPA "
        "16.03.05.761 and .763-.766 when an over-cap spouse elects it "
        "with spouse community income explicitly supplied "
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
        "SSI method and precludes CP budgeting."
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
    )

    def formula_2026_01_01(person, period, parameters):
        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(np.abs(arr64 - rounded) <= half_ulp * 1.01, rounded, arr64)

        ssi_exclusions = parameters(period).gov.ssa.ssi.income.exclusions
        state = person.household("state_code", period)
        earned = _recover_cents(
            person("medicaid_ltss_qit_adjusted_earned_income", period)
        )
        unearned = _recover_cents(
            person("medicaid_ltss_qit_adjusted_unearned_income", period)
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
        oregon_excluded = _recover_cents(
            person("or_medicaid_ltss_excluded_income", period)
        )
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
        in_ssi_excluded = where(
            state == states.IN,
            np.minimum(in_ssi_raw, np.maximum(unearned - va_aa_excluded, 0.0)),
            0.0,
        )
        federal_non_income_raw = _recover_cents(
            max_(person("medicaid_ltss_excluded_non_income", period), 0)
        )
        federal_non_income_state = (
            (state == states.GA) | (state == states.IN) | (state == states.ID)
        )
        federal_non_income_excluded = where(
            federal_non_income_state,
            np.minimum(
                federal_non_income_raw,
                np.maximum(unearned - va_aa_excluded - in_ssi_excluded, 0.0),
            ),
            0.0,
        )
        # Perform the subtraction in float64 on ULP-recovered cent inputs so
        # large gross + exclusion pairs preserve exact cent values while
        # leaving sub-cent synthetic floats untouched and allowing state
        # exclusions (such as Florida's) to offset earned or unearned income.
        non_de_budget = np.maximum(
            gross
            - washington_excluded
            - texas_excluded
            - florida_excluded
            - colorado_excluded
            - oregon_excluded
            - va_aa_excluded
            - in_ssi_excluded
            - federal_non_income_excluded,
            0.0,
        )
        # IDAPA 16.03.05.763-.766 & .872.02: Idaho permits a married
        # institutional applicant budgeted as an individual (with either a
        # community spouse or a spouse institutionalized elsewhere) who is
        # not income-eligible under federal name-on-the-check attribution
        # to elect the community-property (CP) method for initial income
        # eligibility when spouse community income is explicitly supplied
        # (>= 0; default -1 fails closed to name-on-check). Only pre-QIT
        # community income is halved; each spouse retains legally separate
        # income, and valid Miller Trust deposits (IDAPA § 872.02(b)) are
        # deducted from the applicant's allocated CP share rather than halved.
        id_has_cs = person("medicaid_ltss_has_community_spouse", period)
        id_two_spouse_unit = person.marital_unit.nb_persons() == 2
        id_married = (state == states.ID) & (id_has_cs | id_two_spouse_unit)
        p_id = parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.id
        ssi_fbr = parameters(period).gov.ssa.ssi.amount.individual
        id_sil = round(float(ssi_fbr * p_id.special_income_limit.rate), 2)
        id_cs_income_raw = _recover_cents(
            person("medicaid_ltss_community_spouse_countable_income", period)
        )
        id_has_cs_income = id_cs_income_raw >= 0.0
        id_cs_income = np.maximum(id_cs_income_raw, 0.0)
        pre_qit_gross = _recover_cents(
            max_(person("medicaid_ltss_gross_earned_income", period), 0)
        ) + _recover_cents(
            max_(person("medicaid_ltss_gross_unearned_income", period), 0)
        )
        id_qit_excluded = np.maximum(pre_qit_gross - gross, 0.0)
        id_pre_qit_countable = np.maximum(
            pre_qit_gross - va_aa_excluded - federal_non_income_excluded, 0.0
        )
        id_separate = np.minimum(
            _recover_cents(
                max_(person("medicaid_ltss_applicant_separate_income", period), 0)
            ),
            id_pre_qit_countable,
        )
        id_community_applicant = np.maximum(id_pre_qit_countable - id_separate, 0.0)
        id_cp_share = (id_community_applicant + id_cs_income) / 2.0 + id_separate
        id_cp_budget = np.maximum(id_cp_share - id_qit_excluded, 0.0)
        # IDAPA 16.03.05.761: when both spouses in a two-spouse marital unit
        # are institutionalized (neither has a community spouse) and one
        # institutional spouse elects the CP method because it lowers an
        # over-cap name-on-check budget, both institutional spouses must use
        # the shared CP method rather than mixing CP and name-on-check. If
        # the second spouse omitted the reciprocal spouse-income input (-1),
        # infer their spouse's community income from the marital unit.
        setting = person("medicaid_ltss_setting", period)
        waiver = person("medicaid_ltss_waiver", period)
        id_institutional = (
            (setting == setting.possible_values.INSTITUTIONAL)
            & (waiver == waiver.possible_values.NONE)
            & person("is_ssi_aged_blind_disabled", period.this_year)
            & ~person("medicaid_ltss_is_hospital_inpatient", period)
            & (person("medicaid_ltss_non_delaware_assistance_unit_size", period) == 1)
        )
        # IDAPA 16.03.05.762: for a non-FSI married couple (no community
        # spouse), the SSI method is mandatory whenever either spouse
        # receives SSI, receives AABD cash, or has a filed and approved SSI
        # or AABD application, precluding CP budgeting.
        branch_name = getattr(person.simulation, "branch_name", "default")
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
        # Always evaluate id_aabd for Idaho simulations so PolicyEngine's
        # dependency tracker invalidates cached results if a named branch
        # sets an explicit id_aabd input after initial calculation.
        id_aabd_value = (
            person("id_aabd", period)
            if np.any(state == states.ID)
            else np.zeros_like(non_de_budget)
        )
        id_aabd_explicit = (id_aabd_value > 0) if id_aabd_has_input else False
        id_non_fsi_ssi_mandatory = (
            ~id_has_cs
            & id_two_spouse_unit
            & person.marital_unit.any(
                (person("medicaid_ltss_ssi_income", period) > 0)
                | person("receives_ssi", period)
                | id_aabd_explicit
                | person(
                    "id_medicaid_ltss_receives_aabd_cash_or_approved_ssi_aabd",
                    period,
                )
            )
        )
        id_over_sil = np.round(non_de_budget, 6) > id_sil
        id_cp_helps = np.round(id_cp_budget, 6) < np.round(non_de_budget, 6)
        id_cp_elects = (
            (state == states.ID)
            & id_institutional
            & ~id_non_fsi_ssi_mandatory
            & id_has_cs_income
            & id_over_sil
            & id_cp_helps
        )
        id_shared_cp_unit = (
            (state == states.ID)
            & id_institutional
            & ~id_has_cs
            & ~id_non_fsi_ssi_mandatory
            & id_two_spouse_unit
            & person.marital_unit.any(id_cp_elects)
        )
        id_inferred_spouse_community = np.maximum(
            person.marital_unit.sum(id_community_applicant) - id_community_applicant,
            0.0,
        )
        id_effective_cs_income = where(
            id_has_cs_income, id_cs_income, id_inferred_spouse_community
        )
        id_shared_cp_budget = np.maximum(
            (id_community_applicant + id_effective_cs_income) / 2.0
            + id_separate
            - id_qit_excluded,
            0.0,
        )
        non_de_budget = where(
            id_shared_cp_unit,
            id_shared_cp_budget,
            where(
                id_married & ~id_non_fsi_ssi_mandatory & id_has_cs_income & id_over_sil,
                np.minimum(non_de_budget, id_cp_budget),
                non_de_budget,
            ),
        )
        return where(
            state == states.DE,
            delaware_budget,
            non_de_budget,
        )
