from policyengine_us.model_api import *


class medicaid_ltss_csra_resource_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets modeled Medicaid LTSS resource threshold"
    definition_period = MONTH
    documentation = (
        "Tests comprehensive LTSS resources derived from each person's "
        "own countable-resource inventory. Texas, Delaware, New Jersey, "
        "Florida, and Colorado use the SSI resource limits (1 TAC 358.323 "
        "and 358.437; DSSM 20100.2.2 and 20300; N.J.A.C. 10:71-4.5(c)-(d); "
        "Fla. Admin. Code Ann. R. 65A-1.712(1) and 65A-1.716(5)(a)1; "
        "10 CCR 2505-10 § 8.100.7.C.2.a); Washington uses its own "
        "resource standard (WAC 182-513-1350). For an applicant with a "
        "community spouse, Texas, Delaware, New Jersey, and post-July 2003 "
        "Washington calculate the initial CSRA as the greater of the "
        "applicable floor or the fixed statutory one-half of the couple's "
        "snapshot resources under 42 USC 1396r-5(c)(1)(A)(ii) and (f)(2)(A), "
        "capped at the federal maximum. Florida allocates the flat federal "
        "maximum (Fla. Admin. Code Ann. R. 65A-1.712(4)(c) and "
        "65A-1.716(5)(c)1), and Colorado allocates the couple's total "
        "countable resources up to the federal maximum at intake (10 CCR "
        "2505-10 § 8.100.7.M.1.a). Texas, Delaware, and New Jersey use the "
        "first-period snapshot; Washington uses the first day of the beginning month "
        "of the most recent continuous period under WAC 182-513-1355(2)-(4). "
        "Washington instead allocates the federal maximum for continuous "
        "periods starting October 1989 through July 2003. For pre-October "
        "1989 periods there is no CSRA: at both initial and continuing "
        "determinations, one-half of the sum of applicant-sole resources "
        "and the full jointly titled balance is tested against the individual limit, "
        "excluding spouse-sole resources. Those ownership balances are "
        "separate leaf inputs because attributed totals do not reveal title. "
        "Both ownership balances must be reported as nonnegative amounts; "
        "their minus-one defaults mark omitted facts and fail this historical "
        "resource screen closed. Explicit zero balances remain valid. "
        "There is a new determination after a break of at least 30 consecutive "
        "days under WAC 182-513-1350(3)(b)(vi)(A). Texas and New Jersey use "
        "the federal minimum as their floor; Delaware's $25,000 state spousal "
        "share (DSSM 20910.10) sits below the federal minimum, which therefore "
        "governs; Washington's state spousal resource standard sits above it. "
        "Initial eligibility tests both spouses' current resources against "
        "the CSRA plus the applicant's resource limit. For periods starting "
        "on or after October 1989, after the eligibility month in the same "
        "continuous LTSS period, set "
        "medicaid_ltss_is_initial_eligibility_determination to false: community "
        "spouse resources are excluded under 42 USC 1396r-5(c)(4), DSSM 20980, "
        "N.J.A.C. 10:71-4.8(a)3, FL ESS §1640.0315, and 10 CCR 2505-10 "
        "§ 8.100.7.M.1. In New Jersey, Florida, Colorado, Ohio, Oregon, "
        "Alabama, Georgia, Indiana, Idaho, Arizona (A.A.C. R9-28-407(B) "
        "and R9-28-410(B)(1)), Tennessee (Tenn. Comp. R. & Regs. "
        "1200-13-20-.08(5)(f) and (n)1-2, formerly (m)1-2; at initial "
        "eligibility 42 USC 1396r-5(c)(2)(B) governs over TennCare's "
        "declined-CSRMA attribution rule, while a community spouse who "
        "declines receipt of transfer funds via "
        "tn_medicaid_ltss_declined_csrma reduces the continuing "
        "transfer-window cap), and "
        "New Mexico (N.M. Admin. Code §§ 8.281.500.11 and 8.281.500.15(B); "
        "pre-September 30, 1989 community-property resource rules under "
        "8.281.500.15(A) are unmodeled), South Dakota (S.D. Admin. R. "
        "67:46:05:30 $2,000 individual limit; 67:46:07:08 transfer window "
        "until redetermination or reapplication, which may occur earlier "
        "than 12 months), Alaska (7 AAC 40.270(a)(1) "
        "$2,000 individual limit; 7 AAC 100.506(c) transfer window until "
        "first redetermination), and Mississippi (23 Miss. Admin. Code "
        "Pt. 103, R. 1.4(C)(1) and 1.7(A)(1) liberalized $4,000 individual "
        "LTC resource limit under 42 USC 1396a(r)(2); Pt. 105, R. "
        "7.2(D)(3) 90-day transfer window), applicant-held protected CSRA "
        "resources awaiting transfer within an active transfer window "
        "(medicaid_ltss_csra_resources_awaiting_transfer, capped at the "
        "modeled CSRA) are disregarded during continuing eligibility before "
        "testing the remaining applicant resources against the individual "
        "limit. In Ohio (Ohio Admin. Code 5160:1-6-04(E)(6)), Oregon, "
        "Alabama (Ala. Admin. Code r. 560-X-25-.16(10)-(11)), Georgia, "
        "Indiana, Idaho, Arizona (A.A.C. R9-28-410(B)(3)), Tennessee "
        "(Tenn. Comp. R. & Regs. 1200-13-20-.08(5)(n)5.(ii) and "
        ".08(5)(l)1.(i)(II), plus independent federal assignment/"
        "incapacity), New Mexico (42 USC 1396r-5(c)(3)), South Dakota "
        "(42 USC 1396r-5(c)(3)), Alaska (42 USC 1396r-5(c)(3)), and "
        "Mississippi (42 USC 1396r-5(c)(3)), setting "
        "medicaid_ltss_community_spouse_refusal_exception to true at initial "
        "eligibility adds the 42 USC 1396r-5(c)(3) support-assignment / "
        "incapacity / undue-hardship exception without overriding an "
        "ordinary CSRA pass, testing the applicant's own resources (or "
        "solely owned/titled resources in Ohio when "
        "oh_medicaid_ltss_solely_owned_countable_resources is supplied) "
        "against the individual limit. Court and "
        "fair-hearing adjustments, resource-hardship overrides, and "
        "detailed state asset exclusions are not modeled. Note on numeric "
        "precision: PolicyEngine Core stores float currency inputs as "
        "IEEE-754 float32, which preserves every cent injectively below "
        "$131,072 (half-ULP < $0.005), where this formula applies exact "
        "cent recovery; for individual resource balances at or above "
        "$131,072 (ULP >= $0.015625), adjacent one-cent inputs such as "
        "$132,000.01/$132,000.02 or $162,660.98/$162,660.99 quantize to "
        "identical float32 bit patterns at input ingestion before formulas "
        "execute, so pairs involving any balance >= $131,072 use symmetric "
        "float32 arithmetic rather than asymmetric one-sided cent recovery."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_2",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-358-323",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/11/2026/06/2026-SSI-Related-Income-Standards-and-Medicare-Premiums.pdf#page=2",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=69",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1350",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1355",
        "https://www.hca.wa.gov/assets/free-or-low-cost/income-standards-20260101.pdf#page=3",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-5",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-712",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://ffic.myflfamilies.com/manual/1630.pdf#page=16",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-3-05.1",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0015",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=329896",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.06",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a1/2026-abd-limits/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-14",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=54",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-407",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/ResourceAssessment.pdf#page=5",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.law.cornell.edu/regulations/south-dakota/ARSD-67-46-05-30",
        "https://sdlegislature.gov/Rules/Administrative/67:46:07:08",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-40.270",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.506",
        "https://www.law.cornell.edu/regulations/mississippi/23-Miss-Code-R-103-1.4",
        "https://www.law.cornell.edu/regulations/mississippi/23-Miss-Code-R-103-1.7",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=24",
    )

    def formula_2026_01_01(person, period, parameters):
        from policyengine_us.tools.ltss_mn_inputs import compute_ltss_month_age

        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        pathway = person("medicaid_ltss_financial_pathway", period)
        pathways = pathway.possible_values
        assistance_unit_size = person("medicaid_ltss_assistance_unit_size", period)
        resources = person("medicaid_ltss_countable_resources", period)
        _cr_sim = getattr(person, "simulation", None)
        _cr_bn = getattr(_cr_sim, "branch_name", "default")
        _cr_h = (
            person.get_holder("medicaid_ltss_countable_resources")
            if _cr_sim is not None
            else None
        )
        _cr_direct_in = _cr_h is not None and (
            period in _cr_h.get_input_periods(branch_name=_cr_bn)
        )
        _cr_row_direct = np.full(person.count, bool(_cr_direct_in), dtype=bool)
        if _cr_direct_in:
            _cr_mk_h = (
                person.get_holder("medicaid_ltss_countable_resources_explicit_marker")
                if "medicaid_ltss_countable_resources_explicit_marker"
                in _cr_sim.tax_benefit_system.variables
                else None
            )
            if _cr_mk_h is not None and period in _cr_mk_h.get_input_periods(
                branch_name=_cr_bn
            ):
                _cr_row_exp = np.asarray(
                    person("medicaid_ltss_countable_resources_explicit_marker", period),
                    dtype=bool,
                )
                _cr_row_direct = _cr_row_exp
                if not np.all(_cr_row_exp):
                    _ind_res = person(
                        "medicaid_ltss_individual_countable_resources", period
                    )
                    _ind_res_au = where(
                        assistance_unit_size == 2,
                        person.marital_unit.sum(_ind_res),
                        _ind_res,
                    )
                    resources = where(_cr_row_exp, resources, _ind_res_au)

        ssi_resource_limit = parameters(period).gov.ssa.ssi.eligibility.resources.limit
        texas_or_delaware = (state == states.TX) | (state == states.DE)
        transfer_window_state = (
            (state == states.NJ)
            | (state == states.FL)
            | (state == states.CO)
            | (state == states.OH)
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
            | (state == states.WI)
            | (state == states.RI)
            | (state == states.LA)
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
            | (state == states.CA)
            | (state == states.NY)
            | (state == states.DC)
        )
        individual_ssi_resource_state = texas_or_delaware | (
            transfer_window_state
            & (state != states.MS)
            & (state != states.PA)
            & (state != states.MI)
            & (state != states.RI)
            & (state != states.MD)
            & (state != states.NC)
            & (state != states.KS)
            & (state != states.NE)
            & (state != states.UT)
            & (state != states.MT)
            & (state != states.ND)
            & (state != states.MA)
            & (state != states.MN)
            & (state != states.MO)
            & (state != states.CT)
            & (state != states.IL)
            & (state != states.ME)
            & (state != states.NH)
            & (state != states.VT)
            & (state != states.HI)
            & (state != states.CA)
            & (state != states.NY)
            & (state != states.DC)
        )
        # Virginia Families & Children institutional group (DMAS M1460.200,
        # M1460.500, M0330.501, & M0310.105): children under age 18 (including
        # disabled children who qualify under the F&C / Special Income under-18
        # covered group) have NO resource test ONLY under SPECIAL_INCOME;
        # disabled children who fail the 300% cap and enter ABD medically needy
        # spenddown (INSTITUTIONAL_MEDICALLY_NEEDY) remain subject to the
        # $2,000 ABD resource limit under DMAS M1460.500. Unmarried non-ABD
        # individuals ages 18-20 in an ICF/IID or qualifying foster care have a
        # $1,000 resource limit. Applies DMAS M0310.105 birthday-month rule per
        # person (eligible through birthday month unless birthday falls on the
        # 1st of the month).
        va_non_abd_under_18 = np.zeros_like(assistance_unit_size, dtype=bool)
        va_non_abd_18_to_20_unmarried = np.zeros_like(assistance_unit_size, dtype=bool)
        if np.any(state == states.VA):
            va_abd = person("is_ssi_aged_blind_disabled", period.this_year)
            va_sim = getattr(person, "simulation", None)
            va_bn = getattr(va_sim, "branch_name", "default")
            va_has_age_input = False
            va_has_by_input = False
            if va_sim is not None:
                age_h = person.get_holder("age")
                va_has_age_input = age_h is not None and (
                    period.this_year in set(age_h.get_input_periods(branch_name=va_bn))
                )
                if "birth_year" in va_sim.tax_benefit_system.variables:
                    by_h = person.get_holder("birth_year")
                    va_has_by_input = by_h is not None and (
                        period.this_year
                        in set(by_h.get_input_periods(branch_name=va_bn))
                    )
            va_age = person("age", period.this_year)
            va_has_by_row = np.zeros_like(assistance_unit_size, dtype=bool)
            if va_has_by_input:
                va_by = person("birth_year", period.this_year)
                va_has_by_row = va_by > 0
                va_age = np.where(va_has_by_row, period.start.year - va_by, va_age)
            va_valid_age = (va_age > 0) | va_has_age_input | va_has_by_row
            va_bm = person("social_security_birth_month", period.this_year)
            va_bd = person("social_security_birth_day", period.this_year)
            va_has_bm = (va_bm > 0) | va_has_by_row
            va_eff_bm = np.where(va_bm > 0, va_bm, 7)
            va_eff_bd = np.where(va_bm > 0, np.where(va_bd > 0, va_bd, 2), 1)
            cur_m = period.start.month
            va_before_age_out = (cur_m < va_eff_bm) | (
                (cur_m == va_eff_bm) & (va_eff_bd > 1)
            )
            va_eff_age = np.where(va_has_bm & va_before_age_out, va_age - 1, va_age)
            va_18_to_20_category = person("va_medicaid_ltss_is_icf_iid", period) | (
                person("va_medicaid_ltss_is_qualifying_foster_care_18_to_20", period)
            )
            va_non_abd_under_18 = (
                (state == states.VA)
                & (pathway == pathways.SPECIAL_INCOME)
                & va_valid_age
                & (va_eff_age < 18)
                & (assistance_unit_size == 1)
            )
            # DMAS M0330.501 & M1460.400: non-ABD ICF/IID or qualifying foster-
            # care applicants ages 18-20 without a community spouse use the
            # $1,000 F&C resource limit (even when married without a community
            # spouse); applicants with a community spouse use $2,000 + CSRA.
            va_non_abd_18_to_20_unmarried = (
                (state == states.VA)
                & (~va_abd)
                & va_valid_age
                & (va_eff_age >= 18)
                & (va_eff_age < 21)
                & va_18_to_20_category
                & ~person("medicaid_ltss_has_community_spouse", period)
            )
        # Rhode Island 210-RICR-50-00-1 § 1.9(A)(1)(a)-(b): SSI-eligible
        # beneficiaries (cash SSI recipients and confirmed § 1619(b)
        # beneficiaries) without a group-size or LTSS-related re-evaluation
        # trigger remain under the $2,000 SSI resource standard rather than
        # the $4,000 general LTSS resource limit.
        ri_ssi_group_limit = np.zeros_like(state == states.RI, dtype=bool)
        if np.any(state == states.RI):
            ri_sim_r = getattr(person, "simulation", None)
            ri_bn_r = getattr(ri_sim_r, "branch_name", "default")
            ri_ssi_h_r = (
                person.get_holder("ssi")
                if ri_sim_r is not None
                and "ssi" in ri_sim_r.tax_benefit_system.variables
                else None
            )
            ri_ssi_in_ps_r = (
                set(ri_ssi_h_r.get_input_periods(branch_name=ri_bn_r))
                & set(ri_ssi_h_r.get_known_periods(branch_name=ri_bn_r))
                if ri_ssi_h_r is not None
                else set()
            )
            ri_ssi_cash_r = np.zeros(person.count, dtype=bool)
            if period in ri_ssi_in_ps_r:
                ri_ssi_cash_r = ri_ssi_cash_r | (person("ssi", period) > 0)
            if period.this_year in ri_ssi_in_ps_r:
                ri_ssi_cash_r = ri_ssi_cash_r | (person("ssi", period.this_year) > 0)
            from policyengine_us.tools.ltss_mn_inputs import receives_ssi_for_period

            ri_ssi_elig_r = person(
                "medicaid_ltss_has_section_1619b_ssi_status", period
            ) | (
                ~person("ri_medicaid_ltss_ssi_requires_reevaluation", period)
                & (
                    (person("medicaid_ltss_ssi_income", period) > 0)
                    | receives_ssi_for_period(person, period, branch_name=ri_bn_r)
                    | ri_ssi_cash_r
                )
            )
            ri_ssi_group_limit = (state == states.RI) & ri_ssi_elig_r
        resource_limit = select(
            [
                va_non_abd_18_to_20_unmarried & (assistance_unit_size == 1),
                individual_ssi_resource_state & (assistance_unit_size == 1),
                texas_or_delaware & (assistance_unit_size == 2),
                (state == states.WA) & (assistance_unit_size == 1),
                (state == states.MS) & (assistance_unit_size == 1),
                (state == states.MI) & (assistance_unit_size == 1),
                ri_ssi_group_limit & (assistance_unit_size == 1),
                (state == states.RI) & (assistance_unit_size == 1),
                (state == states.PA)
                & (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
                & (assistance_unit_size == 1),
                (state == states.PA)
                & (pathway != pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
                & (assistance_unit_size == 1),
                (state == states.MD)
                & (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
                & (assistance_unit_size == 1),
                (state == states.MD)
                & (pathway != pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
                & (assistance_unit_size == 1),
                (state == states.NC) & (assistance_unit_size == 1),
                (state == states.KS) & (assistance_unit_size == 1),
                (state == states.NE) & (assistance_unit_size == 1),
                (state == states.UT) & (assistance_unit_size == 1),
                (state == states.MT) & (assistance_unit_size == 1),
                (state == states.ND) & (assistance_unit_size == 1),
                (state == states.MA) & (assistance_unit_size == 1),
                (state == states.MA) & (assistance_unit_size == 2),
                (state == states.MN) & (assistance_unit_size == 1),
                (state == states.MN) & (assistance_unit_size == 2),
                (state == states.MO) & (assistance_unit_size == 1),
                (state == states.MO)
                & (assistance_unit_size == 2)
                & (person.marital_unit.nb_persons() == 2)
                & person.marital_unit(
                    "mo_medicaid_ltss_spouses_share_same_room", period
                )
                & (
                    person.marital_unit.sum(
                        (
                            person("medicaid_ltss_setting", period)
                            == person(
                                "medicaid_ltss_setting", period
                            ).possible_values.INSTITUTIONAL
                        )
                        & (pathway != pathways.UNMODELED)
                    )
                    == 2
                ),
                (state == states.MO) & (assistance_unit_size == 2),
                (state == states.CT) & (assistance_unit_size == 1),
                (state == states.CT)
                & (assistance_unit_size == 2)
                & (person.marital_unit.nb_persons() == 2)
                & (
                    person.marital_unit.sum(
                        person("medicaid_ltss_setting", period)
                        == person(
                            "medicaid_ltss_setting", period
                        ).possible_values.INSTITUTIONAL
                    )
                    == 2
                ),
                (state == states.IL) & (assistance_unit_size == 1),
                (state == states.IL)
                & (assistance_unit_size == 2)
                & (person.marital_unit.nb_persons() == 2)
                & (
                    person.marital_unit.sum(
                        person("medicaid_ltss_setting", period)
                        == person(
                            "medicaid_ltss_setting", period
                        ).possible_values.INSTITUTIONAL
                    )
                    == 2
                ),
                (state == states.ME) & (assistance_unit_size == 1),
                (state == states.ME)
                & (assistance_unit_size == 2)
                & (person.marital_unit.nb_persons() == 2)
                & (
                    person.marital_unit.sum(
                        person("medicaid_ltss_setting", period)
                        == person(
                            "medicaid_ltss_setting", period
                        ).possible_values.INSTITUTIONAL
                    )
                    == 2
                ),
                (state == states.NH)
                & (assistance_unit_size == 1)
                & (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
                & (
                    compute_ltss_month_age(
                        person,
                        period,
                        branch_name=getattr(
                            getattr(person, "simulation", None),
                            "branch_name",
                            "default",
                        ),
                    )[0]
                    < 18
                ),
                (state == states.NH) & (assistance_unit_size == 1),
                (state == states.VT) & (assistance_unit_size == 1),
                (state == states.VT) & (assistance_unit_size == 2),
                (state == states.HI) & (assistance_unit_size == 1),
                (state == states.HI) & (assistance_unit_size == 2),
                (state == states.CA) & (assistance_unit_size == 1),
                (state == states.CA) & (assistance_unit_size == 2),
                (state == states.NY) & (assistance_unit_size == 1),
                (state == states.NY) & (assistance_unit_size == 2),
                (state == states.DC) & (assistance_unit_size == 1),
                (state == states.DC) & (assistance_unit_size == 2),
            ],
            [
                p.va.resources.families_and_children_18_to_20_unmarried,
                ssi_resource_limit.individual,
                ssi_resource_limit.couple,
                p.wa.resources.individual,
                p.ms.resources.individual,
                p.mi.resources.individual,
                ssi_resource_limit.individual,
                p.ri.resources.individual,
                p.pa.resources.mno_individual,
                p.pa.resources.nmp_individual,
                p.md.resources.medically_needy_individual,
                p.md.resources.categorically_needy_individual,
                p.nc.resources.individual,
                p.ks.resources.individual,
                p.ne.resources.individual,
                p.ut.resources.individual,
                p.mt.resources.individual,
                p.nd.resources.individual,
                p.ma.resources.individual,
                p.ma.resources.couple,
                p.mn.resources.individual,
                p.mn.resources.couple,
                p.mo.resources.individual,
                p.mo.resources.couple,
                p.mo.resources.individual,
                p.ct.resources.individual,
                p.ct.resources.couple,
                p.il.resources.individual,
                p.il.resources.couple,
                p.me.resources.individual
                + min_(
                    max_(person("me_medicaid_ltss_excluded_savings", period), 0),
                    p.me.resources.savings_exclusion_individual,
                ),
                p.me.resources.couple
                + min_(
                    max_(
                        person.marital_unit.sum(
                            max_(person("me_medicaid_ltss_excluded_savings", period), 0)
                        ),
                        0,
                    ),
                    p.me.resources.savings_exclusion_couple,
                ),
                p.nh.resources.medically_needy_minor_individual,
                p.nh.resources.individual,
                p.vt.resources.individual,
                p.vt.resources.couple,
                p.hi.resources.individual,
                p.hi.resources.couple,
                p.ca.resources.individual,
                p.ca.resources.couple,
                p.ny.resources.individual,
                where(
                    person("ny_medicaid_ltss_is_entry_or_temporary_stay", period),
                    p.ny.resources.couple,
                    p.ny.resources.individual,
                ),
                p.dc.resources.individual,
                p.dc.resources.couple,
            ],
            default=0,
        )

        def _recover_cents_legacy(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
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

        resources64 = _recover_cents(resources)
        resources_cents = np.asarray(
            person("medicaid_ltss_countable_resources_cents", period), dtype=np.int64
        )
        spouse_resources_cents = np.asarray(
            person("medicaid_ltss_community_spouse_countable_resources_cents", period),
            dtype=np.int64,
        )
        has_res_cents = resources_cents >= 0
        has_resources_cents = has_res_cents
        has_sp_cents = spouse_resources_cents >= 0
        resources_f32_top = np.asarray(resources, dtype=np.float32)
        resources_res_top = np.asarray(
            person("medicaid_ltss_countable_resources_precision_residual", period),
            dtype=np.float32,
        )
        res_top_max_ulp = (
            float(np.spacing(np.max(np.abs(resources_f32_top))))
            if resources_f32_top.size
            else 0.0
        )
        res_top_lim = np.maximum(
            512.0 * np.spacing(np.abs(resources_f32_top)).astype(np.float64),
            8.0 * res_top_max_ulp,
        )
        res_top_valid = (resources_res_top != 0.0) & (
            np.abs(resources_res_top.astype(np.float64)) <= res_top_lim
        )
        resources64 = where(
            has_res_cents,
            resources_cents / 100.0,
            where(
                res_top_valid,
                resources_f32_top.astype(np.float64)
                + resources_res_top.astype(np.float64),
                resources64,
            ),
        )
        resource_limit64 = _recover_cents(resource_limit)
        has_community_spouse = person("medicaid_ltss_has_community_spouse", period)
        # IDAPA 16.03.05.761-.767: when an Idaho non-FSI two-spouse couple
        # uses the shared community-property method for income, both spouses'
        # countable resources must also be evaluated under the 50/50 CP
        # method rather than mixing CP income with SSI-attributed resources.
        id_non_fsi_couple = (
            (state == states.ID)
            & ~has_community_spouse
            & (person.marital_unit.nb_persons() == 2)
        )
        if np.any(id_non_fsi_couple):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_individual_countable_income import (
                _compute_individual_income_and_id_non_fsi_cp,
            )

            _, id_shared_cp_unit = _compute_individual_income_and_id_non_fsi_cp(
                person, period, parameters
            )
            # IDAPA 16.03.05.764: split only marital community resources 50/50
            # while each spouse retains 100% of legally separate resources.
            id_sep_res64 = np.minimum(
                _recover_cents(
                    max_(
                        person("medicaid_ltss_applicant_separate_resources", period), 0
                    )
                ),
                resources64,
            )
            id_comm_res64 = np.maximum(resources64 - id_sep_res64, 0.0)
            id_cp_res64 = person.marital_unit.sum(id_comm_res64) / 2.0 + id_sep_res64
            no_cs_resources64 = where(
                id_shared_cp_unit,
                id_cp_res64,
                resources64,
            )
        else:
            no_cs_resources64 = resources64
        no_community_spouse_eligible = np.round(no_cs_resources64, 6) <= np.round(
            resource_limit64, 6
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

        csra = person("medicaid_ltss_csra", period)
        csra64 = _recover_cents(csra)
        csra_cents = person("medicaid_ltss_csra_cents", period)
        branch_name = getattr(person.simulation, "branch_name", "default")
        csra_holder = (
            person.get_holder("medicaid_ltss_csra")
            if getattr(person, "simulation", None) is not None
            else None
        )
        direct_csra_period = (
            csra_holder is not None
            and period in csra_holder.get_input_periods(branch_name=branch_name)
        )
        csra_f32 = np.asarray(csra, dtype=np.float32)
        direct_csra_override_mask = np.zeros(person.count, dtype=bool)
        if direct_csra_period:
            # Isolate direct dollar medicaid_ltss_csra overrides per person via
            # medicaid_ltss_csra_explicit_input_marker (populated by
            # preprocess_situation for sparse inputs/axes and set all-True by
            # dense set_input calls), so omitted households preserve statutory
            # CSRA calculations while explicit $0 / -0.0 inputs are honored.
            marker_holder = (
                person.get_holder("medicaid_ltss_csra_explicit_input_marker")
                if getattr(person, "simulation", None) is not None
                else None
            )
            has_marker_for_period = (
                marker_holder is not None
                and period in marker_holder.get_input_periods(branch_name=branch_name)
            )
            b9_csra_mk_h = (
                person.get_holder("medicaid_ltss_csra_explicit_marker")
                if getattr(person, "simulation", None) is not None
                and "medicaid_ltss_csra_explicit_marker"
                in person.simulation.tax_benefit_system.variables
                else None
            )
            has_b9_csra_mk = (
                b9_csra_mk_h is not None
                and period in b9_csra_mk_h.get_input_periods(branch_name=branch_name)
            )
            if has_marker_for_period:
                direct_csra_override_mask = np.asarray(
                    person("medicaid_ltss_csra_explicit_input_marker", period),
                    dtype=bool,
                )
            elif has_b9_csra_mk:
                direct_csra_override_mask = np.asarray(
                    person("medicaid_ltss_csra_explicit_marker", period),
                    dtype=bool,
                )
            else:
                direct_csra_override_mask = np.ones(person.count, dtype=bool)
        csra_ov_v = np.asarray(
            person("medicaid_ltss_csra_override", period), dtype=np.float32
        )
        csra_ov_explicit = csra_ov_v >= 0
        direct_csra_override_mask = direct_csra_override_mask | csra_ov_explicit
        csra_reformed = False
        var_fn = None
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            var_obj = person.simulation.tax_benefit_system.variables.get(
                "medicaid_ltss_csra"
            )
            base_obj = _baseline_system.variables.get("medicaid_ltss_csra")
            if var_obj is None or base_obj is None:
                csra_reformed = True
            else:
                var_fn = var_obj.get_formula(period)
                base_fn = base_obj.get_formula(period)
                csra_abolished = False
                try:
                    _ab = parameters(period).gov.abolitions
                    csra_abolished = "medicaid_ltss_csra" in _ab and bool(
                        _ab["medicaid_ltss_csra"]
                    )
                except Exception:
                    pass
                var_end = getattr(var_obj, "end", None)
                base_end = getattr(base_obj, "end", None)
                end_changed = False
                if var_end != base_end:
                    period_start = str(period.start)
                    end_changed = (
                        var_end is not None and str(var_end) < period_start
                    ) != (base_end is not None and str(base_end) < period_start)
                csra_reformed_body = (
                    getattr(var_obj, "is_neutralized", False)
                    or getattr(var_obj, "is_deleted", False)
                    or csra_abolished
                    or end_changed
                    or bool(getattr(var_obj, "adds", None))
                    or bool(getattr(var_obj, "subtracts", None))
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
                csra_df_mask = np.ones_like(csra, dtype=bool)
                var_df_name = getattr(var_obj, "defined_for", None)
                if var_df_name is not None:
                    csra_df_mask = (
                        np.asarray(
                            person.simulation.calculate(
                                var_df_name, period, map_to="person"
                            ),
                            dtype=np.float64,
                        )
                        > 0
                    )
                csra_reformed = csra_reformed_body
        else:
            csra_df_mask = np.ones_like(csra, dtype=bool)
        csra_abolished = bool(
            parameters(period).gov.abolitions.medicaid_ltss_csra
        ) or bool(getattr(var_obj, "is_neutralized", False))
        has_csra_cents = (
            (csra_cents >= 0)
            & ~direct_csra_override_mask
            & (not csra_abolished)
            & (not csra_reformed)
            & csra_df_mask
        )

        def _resolve_csra_carryover_64(explicit_mask_in):
            fb_arr = np.array(
                person.simulation._cast_formula_result(
                    np.full(csra.shape, var_default), var_obj
                ),
                copy=True,
            )
            up_path = getattr(var_obj, "uprating", None)
            auto_co = bool(
                getattr(
                    person.simulation.tax_benefit_system,
                    "auto_carry_over_input_variables",
                    False,
                )
                and getattr(var_obj, "calculate_output", None) is None
            )
            if csra_holder is not None and (up_path is not None or auto_co):
                def_p = getattr(var_obj, "definition_period", None)
                csra_in_ps = list(
                    csra_holder.get_input_periods(branch_name=branch_name)
                )
                try:
                    from policyengine_core.simulations.simulation import (
                        _latest_input_key as _core_latest_key,
                    )
                except ImportError:

                    def _core_latest_key(p_k, dp):
                        return (p_k.unit == dp, p_k.start, p_k.stop)

                # Match Core's exact two-phase fallback order:
                # 1) Explicit variable.uprating runs first on earlier
                #    definition_period inputs (< period.start), even when
                #    auto_carry_over_input_variables is False and ahead of
                #    compound periods starting at period.start;
                # 2) auto_carry_over_input_variables fills any remaining rows.
                uprate_ps = (
                    sorted(
                        (
                            kp
                            for kp in csra_in_ps
                            if kp.unit == def_p and kp.start < period.start
                        ),
                        key=lambda p_k: _core_latest_key(p_k, def_p),
                        reverse=True,
                    )
                    if up_path is not None
                    else []
                )
                carry_ps = (
                    sorted(
                        (
                            kp
                            for kp in csra_in_ps
                            if kp != period
                            and kp.start <= period.start
                            and kp not in set(uprate_ps)
                        ),
                        key=lambda p_k: _core_latest_key(p_k, def_p),
                        reverse=True,
                    )
                    if auto_co
                    else []
                )
                ordered_phases = [
                    *((kp, True) for kp in uprate_ps),
                    *((kp, False) for kp in carry_ps),
                ]
                if ordered_phases:
                    csra_m_h = person.get_holder(
                        "medicaid_ltss_csra_explicit_input_marker"
                    )
                    csra_m_ps = (
                        set(csra_m_h.get_input_periods(branch_name=branch_name))
                        if csra_m_h is not None
                        else set()
                    )
                    resolved = np.array(explicit_mask_in, dtype=bool, copy=True)
                    for kp, do_uprate in ordered_phases:
                        if np.all(resolved):
                            break
                        kp_vals = csra_holder.get_array(kp, branch_name=branch_name)
                        if kp_vals is None:
                            continue
                        if kp in csra_m_ps:
                            kp_exp = np.asarray(
                                csra_m_h.get_array(kp, branch_name=branch_name),
                                dtype=bool,
                            )
                        elif (
                            getattr(kp, "unit", None) == "year"
                            and kp.first_month in csra_m_ps
                        ):
                            kp_exp = np.asarray(
                                csra_m_h.get_array(
                                    kp.first_month, branch_name=branch_name
                                ),
                                dtype=bool,
                            )
                        else:
                            kp_exp = np.ones(fb_arr.shape, dtype=bool)
                        take = (~resolved) & kp_exp
                        if np.any(take):
                            kp_use = kp_vals
                            if do_uprate and up_path is not None:
                                try:
                                    from policyengine_core.parameters import (
                                        get_parameter as _get_param,
                                    )
                                    from policyengine_core.simulations.simulation import (
                                        _uprating_index_value as _up_idx_val,
                                    )

                                    up_node = _get_param(
                                        person.simulation.tax_benefit_system.parameters,
                                        up_path,
                                    )
                                    v_src = _up_idx_val(up_node, kp.start)
                                    v_dst = _up_idx_val(up_node, period.start)
                                    if (
                                        v_src is not None
                                        and v_dst is not None
                                        and v_src != 0
                                    ):
                                        # Multiply directly on Core's float32
                                        # holder array (matching Core's exact
                                        # `holder.get_array(...) * uprating_factor`
                                        # semantics under NumPy NEP 50).
                                        kp_use = kp_vals * (v_dst / v_src)
                                except Exception:
                                    pass
                            fb_arr = np.where(take, kp_use, fb_arr)
                            resolved = resolved | take
            if getattr(var_obj, "defined_for", None) is not None:
                fb_arr = np.where(csra_df_mask, fb_arr, var_default)
            return _recover_cents_legacy(
                person.simulation._cast_formula_result(fb_arr, var_obj)
            )

        base_csra64 = _recover_cents_legacy(csra)
        if direct_csra_period and np.any(~direct_csra_override_mask):
            var_default = float(getattr(var_obj, "default_value", 0.0))
            var_end = getattr(var_obj, "end", None)
            default_cast64 = (
                _recover_cents_legacy(
                    person.simulation._cast_formula_result(
                        np.full(csra.shape, var_default), var_obj
                    )
                )
                if var_obj is not None
                else np.full_like(base_csra64, var_default, dtype=np.float64)
            )
            if csra_abolished:
                fallback_csra64 = np.zeros_like(base_csra64, dtype=np.float64)
            elif var_end is not None and str(var_end) < str(period.start):
                fallback_csra64 = default_cast64
            elif getattr(var_obj, "defined_for", None) is not None and not np.any(
                csra_df_mask & (~direct_csra_override_mask)
            ):
                fallback_csra64 = default_cast64
            elif var_obj is not None:
                from policyengine_core.simulations.simulation import _formula_simulation

                _csra_tok = _formula_simulation.set(person.simulation)
                try:
                    _csra_raw_fb = person.simulation._run_formula(
                        var_obj, person, period
                    )
                finally:
                    _formula_simulation.reset(_csra_tok)
                if _csra_raw_fb is None:
                    fallback_csra64 = _resolve_csra_carryover_64(
                        direct_csra_override_mask
                    )
                else:
                    if getattr(var_obj, "defined_for", None) is not None:
                        _csra_raw_fb = np.where(csra_df_mask, _csra_raw_fb, var_default)
                    _csra_cast = person.simulation._cast_formula_result(
                        _csra_raw_fb, var_obj
                    )
                    fallback_csra64 = _recover_cents_legacy(_csra_cast)
            else:
                fallback_csra64 = base_csra64
            base_csra64 = where(
                direct_csra_override_mask,
                base_csra64,
                fallback_csra64,
            )
        elif (
            not direct_csra_period
            and getattr(person, "simulation", None) is not None
            and var_obj is not None
            and not csra_abolished
            and var_obj.get_formula(period) is None
            and not getattr(var_obj, "adds", None)
            and not getattr(var_obj, "subtracts", None)
            and getattr(var_obj, "calculate_output", None) is None
            and (
                getattr(var_obj, "end", None) is None
                or str(getattr(var_obj, "end", None)) >= str(period.start)
            )
        ):
            var_default = float(getattr(var_obj, "default_value", 0.0))
            csra_m_h = person.get_holder("medicaid_ltss_csra_explicit_input_marker")
            csra_m_ps = (
                set(csra_m_h.get_input_periods(branch_name=branch_name))
                if csra_m_h is not None
                else set()
            )
            if csra_holder is not None and any(
                kp.start <= period.start and kp in csra_m_ps
                for kp in csra_holder.get_input_periods(branch_name=branch_name)
            ):
                base_csra64 = _resolve_csra_carryover_64(
                    np.zeros(person.count, dtype=bool)
                )
        _csra_dir_res = np.asarray(
            person("medicaid_ltss_csra_precision_residual", period), dtype=np.float32
        )
        _csra_ov_res = np.asarray(
            person("medicaid_ltss_csra_override_precision_residual", period),
            dtype=np.float32,
        )
        _csra_eff_res = np.where(csra_ov_explicit, _csra_ov_res, _csra_dir_res)
        base_csra64 = np.where(
            (not csra_abolished) & direct_csra_override_mask & (_csra_eff_res != 0.0),
            np.asarray(csra, dtype=np.float32).astype(np.float64)
            + _csra_eff_res.astype(np.float64),
            base_csra64,
        )
        csra64 = where(
            has_csra_cents,
            csra_cents.astype(np.float64) / 100.0,
            base_csra64,
        )
        # Preserve exact float64 50% CSRA precision when an exact-cent
        # first-institutionalization snapshot override is supplied (above
        # PolicyEngine Core's $131,072 float32 ceiling, e.g., $300,000.10
        # snapshot -> exact $150,000.05 CSRA), unless CSRA is directly supplied.
        first_snapshot_cents = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
            period,
        )
        has_snapshot_cents = first_snapshot_cents >= 0
        first_snapshot_f32 = np.asarray(
            person(
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                period,
            ),
            dtype=np.float32,
        )
        first_snapshot_res = np.asarray(
            person(
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        has_snapshot_res = (first_snapshot_res != 0.0) & (
            np.abs(first_snapshot_res.astype(np.float64))
            <= 16.0 * np.spacing(np.abs(first_snapshot_f32)).astype(np.float64)
        )
        exact_snapshot_val64 = np.where(
            has_snapshot_cents,
            first_snapshot_cents.astype(np.float64) / 100.0,
            first_snapshot_f32.astype(np.float64)
            + first_snapshot_res.astype(np.float64),
        )
        has_exact_snapshot = has_snapshot_cents | has_snapshot_res
        ca_app_snap = person(
            "ca_medicaid_ltss_couple_countable_resources_at_application", period
        )
        ca_app_snap_cents = person(
            "ca_medicaid_ltss_couple_countable_resources_at_application_cents", period
        )
        ca_app_snap_res = person(
            "ca_medicaid_ltss_couple_countable_resources_at_application_precision_residual",
            period,
        )
        ca_has_app_snap = (ca_app_snap_cents >= 0) | (ca_app_snap >= 0)
        ca_app_exact64 = where(
            ca_app_snap_cents >= 0,
            ca_app_snap_cents.astype(np.float64) / 100.0,
            np.asarray(ca_app_snap, dtype=np.float32).astype(np.float64)
            + np.asarray(ca_app_snap_res, dtype=np.float32).astype(np.float64),
        )
        ca_snap_exact64 = where(ca_has_app_snap, ca_app_exact64, 0.0)
        ca_has_snap_exact = (
            (state == states.CA)
            & ca_has_app_snap
            & ((ca_app_snap_cents >= 0) | (ca_app_snap_res != 0))
        )
        ca_exact_csra64 = np.minimum(
            np.maximum(ca_snap_exact64, 0.0), float(p.federal.csra.maximum)
        )
        federal_range_snapshot_state = (
            (state == states.TX)
            | (state == states.DE)
            | (state == states.NJ)
            | (state == states.OH)
            | (state == states.OR)
            | (state == states.AL)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
            | (state == states.SD)
            | (state == states.OK)
            | (state == states.KY)
            | (state == states.AR)
            | (state == states.IA)
            | (state == states.SC)
            | (state == states.VA)
            | (state == states.PA)
            | (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.NC)
            | (state == states.KS)
            | (state == states.NE)
            | (state == states.UT)
            | (state == states.MT)
            | (state == states.ND)
            | (state == states.MO)
            | (state == states.CT)
            | (state == states.IL)
            | (state == states.NH)
            | (state == states.NY)
            | (state == states.DC)
        )
        csra_floor64 = select(
            [
                state == states.DE,
                state == states.SC,
                state == states.WI,
                state == states.CT,
                state == states.IL,
                state == states.NY,
            ],
            [
                float(max(p.de.csra.state_minimum, p.federal.csra.minimum)),
                float(max(p.sc.csra.state_minimum, p.federal.csra.minimum)),
                float(max(p.wi.csra.minimum, p.federal.csra.minimum)),
                float(max(p.ct.csra.minimum, p.federal.csra.minimum)),
                float(max(p.il.csra.maximum, p.federal.csra.minimum)),
                float(max(p.ny.csra.state_minimum, p.federal.csra.minimum)),
            ],
            default=float(p.federal.csra.minimum),
        )
        exact_snapshot_csra64 = where(
            state == states.MA,
            np.clip(
                exact_snapshot_val64,
                float(p.federal.csra.minimum),
                float(p.federal.csra.maximum),
            ),
            where(
                state == states.CA,
                ca_exact_csra64,
                np.minimum(
                    np.maximum(
                        exact_snapshot_val64 * float(p.federal.csra.snapshot_share),
                        csra_floor64,
                    ),
                    float(p.federal.csra.maximum),
                ),
            ),
        )
        nj_pre_1989 = (state == states.NJ) & person(
            "nj_medicaid_ltss_pre_october_1989_institutionalization", period
        )
        sd_pre_1989 = (state == states.SD) & person(
            "sd_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ok_pre_1989 = (state == states.OK) & person(
            "ok_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ky_pre_1989 = (state == states.KY) & person(
            "ky_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ar_pre_1989 = (state == states.AR) & person(
            "ar_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ia_pre_1989 = (state == states.IA) & person(
            "ia_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        nv_pre_1989 = (state == states.NV) & person(
            "nv_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        sc_pre_1989 = (state == states.SC) & person(
            "sc_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wy_pre_1989 = (state == states.WY) & person(
            "wy_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        va_pre_1989 = (state == states.VA) & person(
            "va_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        pa_pre_1989 = (state == states.PA) & person(
            "pa_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        mi_pre_1989 = (state == states.MI) & person(
            "mi_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wi_pre_1989 = (state == states.WI) & person(
            "wi_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ri_pre_1989 = (state == states.RI) & person(
            "ri_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        la_pre_1989 = (state == states.LA) & person(
            "la_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wv_pre_1989 = (state == states.WV) & person(
            "wv_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        md_pre_1989 = (state == states.MD) & person(
            "md_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        nc_pre_1989 = (state == states.NC) & person(
            "nc_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ks_pre_1989 = (state == states.KS) & person(
            "ks_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ne_pre_1989 = (state == states.NE) & person(
            "ne_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ut_pre_1989 = (state == states.UT) & person(
            "ut_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        # Candidate: us-mt:medicaid-ltss-pre-mcca-cutoff
        # Candidate: us-mt:medicaid-ltss-csra-snapshot-date
        # Federal 42 U.S.C. § 1396r-5(c)(1)(A) sets the MCCA spousal-impoverishment
        # cutoff at continuous stays beginning on or after September 30, 1989 and
        # computes the resource snapshot as of the beginning of that period (governing
        # over Montana ARM 37.82.1331(1)'s October 1 phrasing and CMA 803-1's
        # first-of-month phrasing).
        mt_pre_1989 = (state == states.MT) & person(
            "mt_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        nd_pre_1989 = (state == states.ND) & person(
            "nd_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ma_pre_1989 = (state == states.MA) & person(
            "ma_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        mn_pre_1989 = (state == states.MN) & person(
            "mn_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        mo_pre_1989 = (state == states.MO) & person(
            "mo_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ct_pre_1989 = (state == states.CT) & person(
            "ct_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        il_pre_1989 = (state == states.IL) & person(
            "il_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        me_pre_1989 = (state == states.ME) & person(
            "me_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        nh_pre_1989 = (state == states.NH) & person(
            "nh_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        vt_pre_1989 = (state == states.VT) & person(
            "vt_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        hi_pre_1989 = (state == states.HI) & person(
            "hi_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ca_pre_1989 = (state == states.CA) & person(
            "ca_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ny_pre_1989 = (state == states.NY) & person(
            "ny_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        dc_pre_1989 = (state == states.DC) & person(
            "dc_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        il_is_init_early = np.asarray(
            person("medicaid_ltss_is_initial_eligibility_determination", period),
            dtype=bool,
        )
        il_prior_raw32 = np.full(person.count, -1.0, dtype=np.float32)
        if np.any((state == states.IL) & ~il_is_init_early):
            il_prior_raw32 = np.asarray(
                person("il_medicaid_ltss_prior_csra_award", period), dtype=np.float32
            )
        exact_snapshot_active = (
            (
                (
                    has_exact_snapshot
                    & (federal_range_snapshot_state | (state == states.MA))
                )
                | ca_has_snap_exact
            )
            & ~nj_pre_1989
            & ~sd_pre_1989
            & ~ok_pre_1989
            & ~ky_pre_1989
            & ~ar_pre_1989
            & ~ia_pre_1989
            & ~nv_pre_1989
            & ~sc_pre_1989
            & ~wy_pre_1989
            & ~va_pre_1989
            & ~pa_pre_1989
            & ~mi_pre_1989
            & ~wi_pre_1989
            & ~ri_pre_1989
            & ~la_pre_1989
            & ~wv_pre_1989
            & ~md_pre_1989
            & ~nc_pre_1989
            & ~ks_pre_1989
            & ~ne_pre_1989
            & ~ut_pre_1989
            & ~mt_pre_1989
            & ~nd_pre_1989
            & ~ma_pre_1989
            & ~mn_pre_1989
            & ~mo_pre_1989
            & ~ct_pre_1989
            & ~il_pre_1989
            & ~me_pre_1989
            & ~nh_pre_1989
            & ~vt_pre_1989
            & ~hi_pre_1989
            & ~ca_pre_1989
            & ~ny_pre_1989
            & ~dc_pre_1989
            & ~((state == states.IL) & ~il_is_init_early & (il_prior_raw32 >= 0.0))
            & ~has_csra_cents
            & ~direct_csra_override_mask
            & (not csra_reformed)
            & (not csra_abolished)
            & csra_df_mask
        )
        csra64 = where(
            exact_snapshot_active,
            exact_snapshot_csra64,
            csra64,
        )
        if np.any((state == states.IL) & ~il_is_init_early):
            il_prior_res32 = np.asarray(
                person("il_medicaid_ltss_prior_csra_award_precision_residual", period),
                dtype=np.float32,
            )
            il_prior_has = (
                (state == states.IL)
                & ~il_is_init_early
                & (il_prior_raw32 >= 0.0)
                & ~has_csra_cents
                & ~direct_csra_override_mask
                & (not csra_reformed)
            )
            il_prior_exact64 = np.where(
                il_prior_res32 != 0.0,
                np.maximum(
                    il_prior_raw32.astype(np.float64)
                    + il_prior_res32.astype(np.float64),
                    0.0,
                ),
                _recover_cents(np.maximum(il_prior_raw32, 0.0)),
            )
            csra64 = where(il_prior_has, il_prior_exact64, csra64)
        tn_declined_f32 = where(
            state == states.TN,
            np.minimum(
                np.maximum(
                    np.asarray(
                        person("tn_medicaid_ltss_declined_csrma", period),
                        dtype=np.float32,
                    ),
                    np.float32(0.0),
                ),
                csra_f32,
            ),
            np.float32(0.0),
        )

        def _is_unique_cent(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            return (
                (rounded.astype(np.float32) == arr32)
                & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
                & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
            )

        csra_u64 = _recover_unique_cent(csra_f32)
        is_batch4_state = (
            (state == states.AZ) | (state == states.TN) | (state == states.NM)
        )
        b4_csra_exact_mask = np.zeros_like(csra_u64, dtype=bool)
        from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_csra import (
            _apply_precision_residual64,
            _compute_batch4_csra_exact64,
            _core_formula_returns_none,
            _probe_exact_formula64,
            _residual_period_match,
        )

        if np.any(is_batch4_state & has_community_spouse):
            sim_cur = getattr(person, "simulation", None)
            csra_h = person.get_holder("medicaid_ltss_csra")
            csra_branch = getattr(sim_cur, "branch_name", "default")
            csra_is_direct_input = (
                csra_h is not None
                and period in csra_h.get_input_periods(branch_name=csra_branch)
            )
            csra_is_reformed = False
            _cv = None
            if sim_cur is not None:
                from policyengine_us.system import system as _baseline_system

                _cv = sim_cur.tax_benefit_system.variables.get("medicaid_ltss_csra")
                _bv = _baseline_system.variables.get("medicaid_ltss_csra")
                if _cv is None or _bv is None:
                    csra_is_reformed = True
                else:
                    _cfn = _cv.get_formula(period)
                    _bfn = _bv.get_formula(period)
                    csra_is_reformed = (
                        getattr(_cv, "is_neutralized", False)
                        or getattr(_cv, "is_deleted", False)
                        or getattr(_cv, "adds", None) is not None
                        or getattr(_cv, "subtracts", None) is not None
                        or getattr(_cv, "defined_for", None) is not None
                        or (
                            _cfn is not _bfn
                            and (
                                _cfn is None
                                or _bfn is None
                                or getattr(_cfn, "__code__", None)
                                != getattr(_bfn, "__code__", None)
                            )
                        )
                    )
            csra_carried_by_none_reform = (
                not csra_is_direct_input
                and csra_is_reformed
                and _cv is not None
                and _core_formula_returns_none(sim_cur, _cv, person, period)
            )
            if csra_is_direct_input or csra_carried_by_none_reform:
                (
                    csra_res_ok,
                    csra_zero_ok,
                    _,
                    csra_matched_res,
                    csra_preserve_f32,
                ) = _residual_period_match(
                    person,
                    period,
                    "medicaid_ltss_csra",
                    "medicaid_ltss_csra_precision_residual",
                    has_calc=not csra_is_direct_input,
                )
                csra_lo = (
                    csra_matched_res
                    if csra_matched_res is not None
                    else np.asarray(
                        person("medicaid_ltss_csra_precision_residual", period),
                        dtype=np.float32,
                    )
                )
                csra_lo_valid = (
                    csra_res_ok
                    & np.isfinite(csra_lo)
                    & (csra_lo != 0.0)
                    & (
                        np.abs(csra_lo.astype(np.float64))
                        <= 0.51 * np.spacing(np.abs(csra_f32)).astype(np.float64)
                    )
                )
                csra_ex64 = csra_f32.astype(np.float64) + csra_lo.astype(np.float64)
                csra_r2 = np.round(csra_ex64, 2)
                csra_snap = np.where(
                    np.abs(csra_ex64 - csra_r2) <= 1e-5,
                    csra_r2,
                    np.round(csra_ex64, 6),
                )
                csra_exact_zero = (csra_zero_ok & (csra_lo == 0.0)) | csra_preserve_f32
                if np.any(csra_preserve_f32):
                    csra_p64 = _probe_exact_formula64(
                        person, period, parameters, "medicaid_ltss_csra", csra_f32
                    )
                else:
                    csra_p64 = csra_f32.astype(np.float64)
                b4_csra_exact_mask = is_batch4_state & (csra_lo_valid | csra_exact_zero)
                csra_u64 = np.where(
                    is_batch4_state & csra_lo_valid,
                    csra_snap,
                    np.where(
                        is_batch4_state & csra_preserve_f32,
                        csra_p64,
                        np.where(
                            is_batch4_state & csra_exact_zero,
                            csra_f32.astype(np.float64),
                            csra_u64,
                        ),
                    ),
                )
            elif not csra_is_reformed:
                exact_b4_csra64 = _compute_batch4_csra_exact64(
                    person, period, parameters
                )
                within_ulp = np.abs(
                    exact_b4_csra64 - csra_f32.astype(np.float64)
                ) <= 0.51 * np.spacing(np.abs(csra_f32)).astype(np.float64)
                b4_csra_exact_mask = is_batch4_state & within_ulp
                csra_u64 = np.where(b4_csra_exact_mask, exact_b4_csra64, csra_u64)
            elif csra_is_reformed:
                csra_ref64 = _probe_exact_formula64(
                    person, period, parameters, "medicaid_ltss_csra", csra_f32
                )
                b4_csra_exact_mask = is_batch4_state
                csra_u64 = np.where(is_batch4_state, csra_ref64, csra_u64)
        if np.any((~is_batch4_state) & has_community_spouse):
            sim_cur_o = getattr(person, "simulation", None)
            csra_h_o = person.get_holder("medicaid_ltss_csra")
            csra_bn_o = getattr(sim_cur_o, "branch_name", "default")
            csra_dir_o = csra_h_o is not None and period in csra_h_o.get_input_periods(
                branch_name=csra_bn_o
            )
            csra_ref_o = False
            if sim_cur_o is not None and not csra_dir_o:
                from policyengine_us.system import system as _baseline_system_o

                _cv_o = sim_cur_o.tax_benefit_system.variables.get("medicaid_ltss_csra")
                _bv_o = _baseline_system_o.variables.get("medicaid_ltss_csra")
                if _cv_o is None or _bv_o is None:
                    csra_ref_o = True
                else:
                    _cfn_o = _cv_o.get_formula(period)
                    _bfn_o = _bv_o.get_formula(period)
                    csra_ref_o = (
                        getattr(_cv_o, "is_neutralized", False)
                        or getattr(_cv_o, "is_deleted", False)
                        or getattr(_cv_o, "adds", None) is not None
                        or getattr(_cv_o, "subtracts", None) is not None
                        or getattr(_cv_o, "defined_for", None) is not None
                        or (
                            _cfn_o is not _bfn_o
                            and (
                                _cfn_o is None
                                or _bfn_o is None
                                or getattr(_cfn_o, "__code__", None)
                                != getattr(_bfn_o, "__code__", None)
                            )
                        )
                    )
            if not csra_dir_o and not csra_ref_o:
                fed_csra_max64 = float(p.federal.csra.maximum)
                fed_csra_min64 = float(p.federal.csra.minimum)
                at_fed_max = (~is_batch4_state) & (
                    csra_f32 == np.float32(fed_csra_max64)
                )
                at_fed_min = (~is_batch4_state) & (
                    csra_f32 == np.float32(fed_csra_min64)
                )
                csra_u64 = np.where(
                    at_fed_max,
                    fed_csra_max64,
                    np.where(at_fed_min, fed_csra_min64, csra_u64),
                )
                b4_csra_exact_mask = b4_csra_exact_mask | at_fed_max | at_fed_min
        raw_tn_declined_f32 = np.asarray(
            person("tn_medicaid_ltss_declined_csrma", period), dtype=np.float32
        )
        tn_declined_lo = np.asarray(
            person("tn_medicaid_ltss_declined_csrma_precision_residual", period),
            dtype=np.float32,
        )
        sim_vars_tn = (
            person.simulation.tax_benefit_system.variables
            if getattr(person, "simulation", None) is not None
            else {}
        )
        tn_dec_var = sim_vars_tn.get("tn_medicaid_ltss_declined_csrma")
        tn_dec_has_calc = tn_dec_var is not None and (
            tn_dec_var.get_formula(period) is not None
            or bool(getattr(tn_dec_var, "adds", None))
            or bool(getattr(tn_dec_var, "subtracts", None))
        )
        (
            tn_dec_nz_ok,
            tn_dec_z_ok,
            _,
            tn_dec_matched_res,
            tn_dec_preserve_f32,
        ) = _residual_period_match(
            person,
            period,
            "tn_medicaid_ltss_declined_csrma",
            "tn_medicaid_ltss_declined_csrma_precision_residual",
            tn_dec_has_calc,
        )
        if tn_dec_matched_res is not None:
            tn_declined_lo = tn_dec_matched_res
        tn_dec_lo_valid = (state == states.TN) & (
            (
                tn_dec_nz_ok
                & np.isfinite(tn_declined_lo)
                & (tn_declined_lo != 0.0)
                & (
                    np.abs(tn_declined_lo.astype(np.float64))
                    <= 0.51 * np.spacing(np.abs(raw_tn_declined_f32)).astype(np.float64)
                )
            )
            | (tn_dec_z_ok & (tn_declined_lo == 0.0))
            | tn_dec_preserve_f32
        )
        tn_declined_exact64 = _apply_precision_residual64(
            person,
            period,
            raw_tn_declined_f32,
            "tn_medicaid_ltss_declined_csrma",
            parameters=parameters,
        )
        tn_declined_csrma64 = where(
            state == states.TN,
            np.minimum(np.maximum(tn_declined_exact64, 0.0), csra_u64),
            0.0,
        )
        both_csra_exact = (
            b4_csra_exact_mask
            | _is_unique_cent(csra_f32)
            | (0.5 * np.spacing(np.abs(csra_f32)).astype(np.float64) < 0.005)
        ) & (
            tn_dec_lo_valid
            | _is_unique_cent(tn_declined_f32)
            | (0.5 * np.spacing(np.abs(tn_declined_f32)).astype(np.float64) < 0.005)
        )
        effective_csra64 = np.maximum(
            where(
                both_csra_exact,
                csra_u64 - tn_declined_csrma64,
                csra_f32.astype(np.float64) - tn_declined_f32.astype(np.float64),
            ),
            0.0,
        )
        # 7 AAC 100.506(b), (e): Alaska deducts the maximum CSRA plus any
        # additional allowance ordered or authorized under subsection (e).
        ak_additional_csra64 = where(
            state == states.AK,
            np.maximum(
                _recover_cents(
                    person("ak_medicaid_ltss_additional_csra_allowance", period)
                ),
                0.0,
            ),
            0.0,
        )
        effective_csra64 = (
            where(
                exact_snapshot_active,
                np.maximum(exact_snapshot_csra64 - tn_declined_csrma64, 0.0),
                effective_csra64,
            )
            + ak_additional_csra64
        )
        spouse_resources = person(
            "medicaid_ltss_community_spouse_countable_resources",
            period,
        )
        spouse_resources64 = _recover_cents(spouse_resources)
        spouse_resources64 = where(
            has_sp_cents, spouse_resources_cents / 100.0, spouse_resources64
        )
        resources_f32 = np.asarray(resources, dtype=np.float32)
        spouse_resources_f32 = np.asarray(spouse_resources, dtype=np.float32)
        res_lo = np.asarray(
            person("medicaid_ltss_countable_resources_precision_residual", period),
            dtype=np.float32,
        )
        sp_lo = np.asarray(
            person(
                "medicaid_ltss_community_spouse_countable_resources_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        sim_res = getattr(person, "simulation", None)
        sim_vars_res = (
            sim_res.tax_benefit_system.variables if sim_res is not None else {}
        )
        res_b = getattr(sim_res, "branch_name", "default")
        from policyengine_us.system import system as _b4_base_sys
        from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_csra import (
            _is_variable_abolished,
        )

        agg_res_obj = sim_vars_res.get("medicaid_ltss_countable_resources")
        agg_res_base = _b4_base_sys.variables.get("medicaid_ltss_countable_resources")
        agg_res_fn = (
            agg_res_obj.get_formula(period) if agg_res_obj is not None else None
        )
        agg_res_base_fn = (
            agg_res_base.get_formula(period) if agg_res_base is not None else None
        )
        agg_res_reformed = agg_res_obj is not None and (
            _is_variable_abolished(sim_res, "medicaid_ltss_countable_resources", period)
            or getattr(agg_res_obj, "is_neutralized", False)
            or getattr(agg_res_obj, "is_deleted", False)
            or bool(getattr(agg_res_obj, "adds", None))
            or bool(getattr(agg_res_obj, "subtracts", None))
            or getattr(agg_res_obj, "defined_for", None)
            != getattr(agg_res_base, "defined_for", None)
            or getattr(agg_res_obj, "default_value", None)
            != getattr(agg_res_base, "default_value", None)
            or getattr(agg_res_obj, "end", None) != getattr(agg_res_base, "end", None)
            or getattr(agg_res_obj, "uprating", None)
            != getattr(agg_res_base, "uprating", None)
            or (
                agg_res_fn is not agg_res_base_fn
                and (
                    agg_res_fn is None
                    or agg_res_base_fn is None
                    or getattr(agg_res_fn, "__code__", None)
                    != getattr(agg_res_base_fn, "__code__", None)
                )
            )
        )
        agg_res_h = (
            person.get_holder("medicaid_ltss_countable_resources")
            if sim_res is not None
            else None
        )
        agg_res_in_ps = (
            set(agg_res_h.get_input_periods(branch_name=res_b))
            if agg_res_h is not None
            else set()
        )
        agg_res_direct = period in agg_res_in_ps
        ind_res_obj = sim_vars_res.get("medicaid_ltss_individual_countable_resources")
        ind_res_has_calc = ind_res_obj is not None and (
            ind_res_obj.get_formula(period) is not None
            or bool(getattr(ind_res_obj, "adds", None))
            or bool(getattr(ind_res_obj, "subtracts", None))
        )
        sp_var_obj = sim_vars_res.get(
            "medicaid_ltss_community_spouse_countable_resources"
        )
        sp_base_obj = _b4_base_sys.variables.get(
            "medicaid_ltss_community_spouse_countable_resources"
        )
        sp_var_fn = sp_var_obj.get_formula(period) if sp_var_obj is not None else None
        sp_base_fn = (
            sp_base_obj.get_formula(period) if sp_base_obj is not None else None
        )
        sp_reformed = sp_var_obj is not None and (
            _is_variable_abolished(
                sim_res, "medicaid_ltss_community_spouse_countable_resources", period
            )
            or getattr(sp_var_obj, "is_neutralized", False)
            or getattr(sp_var_obj, "is_deleted", False)
            or bool(getattr(sp_var_obj, "adds", None))
            or bool(getattr(sp_var_obj, "subtracts", None))
            or getattr(sp_var_obj, "defined_for", None)
            != getattr(sp_base_obj, "defined_for", None)
            or getattr(sp_var_obj, "default_value", None)
            != getattr(sp_base_obj, "default_value", None)
            or getattr(sp_var_obj, "end", None) != getattr(sp_base_obj, "end", None)
            or getattr(sp_var_obj, "uprating", None)
            != getattr(sp_base_obj, "uprating", None)
            or (
                sp_var_fn is not sp_base_fn
                and (
                    sp_var_fn is None
                    or sp_base_fn is None
                    or getattr(sp_var_fn, "__code__", None)
                    != getattr(sp_base_fn, "__code__", None)
                )
            )
        )
        sp_h_obj = (
            person.get_holder("medicaid_ltss_community_spouse_countable_resources")
            if sim_res is not None
            else None
        )
        sp_in_ps = (
            set(sp_h_obj.get_input_periods(branch_name=res_b))
            if sp_h_obj is not None
            else set()
        )
        sp_has_direct = period in sp_in_ps
        if sp_has_direct and not sp_reformed:
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                _row_explicit_input_in_sim,
            )

            _sp_direct_row = _row_explicit_input_in_sim(
                person,
                period,
                "medicaid_ltss_community_spouse_countable_resources",
                branch_name=res_b,
            )
            if not np.all(_sp_direct_row):
                _ext_sp_f32 = np.asarray(
                    max_(
                        person(
                            "medicaid_ltss_non_delaware_community_spouse_countable_resources",
                            period,
                        ),
                        0,
                    ),
                    dtype=np.float32,
                )
                _ind_cr_f32 = np.asarray(
                    max_(
                        person("medicaid_ltss_individual_countable_resources", period),
                        0,
                    ),
                    dtype=np.float32,
                )
                _mu_sp_f32 = np.asarray(
                    person.marital_unit.sum(_ind_cr_f32) - _ind_cr_f32,
                    dtype=np.float32,
                )
                _rep_sp_mu = person.marital_unit.nb_persons() >= 2
                spouse_resources_f32 = np.where(
                    _sp_direct_row,
                    spouse_resources_f32,
                    np.where(_rep_sp_mu, _mu_sp_f32, _ext_sp_f32),
                )
                spouse_resources = spouse_resources_f32
                spouse_resources64 = where(
                    has_sp_cents,
                    spouse_resources_cents / 100.0,
                    _recover_cents(spouse_resources_f32),
                )
        ext_sp_obj = sim_vars_res.get(
            "medicaid_ltss_non_delaware_community_spouse_countable_resources"
        )
        ext_sp_has_calc = ext_sp_obj is not None and (
            ext_sp_obj.get_formula(period) is not None
            or bool(getattr(ext_sp_obj, "adds", None))
            or bool(getattr(ext_sp_obj, "subtracts", None))
        )
        res_lo_h = (
            person.get_holder("medicaid_ltss_countable_resources_precision_residual")
            if sim_res is not None
            else None
        )
        sp_lo_h = (
            person.get_holder(
                "medicaid_ltss_community_spouse_countable_resources_precision_residual"
            )
            if sim_res is not None
            else None
        )
        if agg_res_direct:
            (
                res_lo_nonzero_ok,
                res_lo_zero_ok,
                _,
                _res_m_arr,
                res_preserve_f32,
            ) = _residual_period_match(
                person,
                period,
                "medicaid_ltss_countable_resources",
                "medicaid_ltss_countable_resources_precision_residual",
                has_calc=False,
            )
            if _res_m_arr is not None:
                res_lo = _res_m_arr
        elif agg_res_reformed:
            (
                res_lo_nonzero_ok,
                res_lo_zero_ok,
                _,
                _res_m_arr,
                res_preserve_f32,
            ) = _residual_period_match(
                person,
                period,
                "medicaid_ltss_countable_resources",
                "medicaid_ltss_countable_resources_precision_residual",
                has_calc=True,
            )
            if _res_m_arr is not None:
                res_lo = _res_m_arr
        else:
            (
                res_lo_nonzero_ok,
                res_lo_zero_ok,
                _,
                _res_m_arr,
                res_preserve_f32,
            ) = _residual_period_match(
                person,
                period,
                "medicaid_ltss_individual_countable_resources",
                "medicaid_ltss_individual_countable_resources_precision_residual",
                has_calc=ind_res_has_calc,
            )
            if _res_m_arr is not None:
                res_lo = _res_m_arr

        if sp_has_direct:
            (
                sp_lo_nonzero_ok,
                sp_lo_zero_ok,
                _,
                _sp_m_arr,
                sp_preserve_f32,
            ) = _residual_period_match(
                person,
                period,
                "medicaid_ltss_community_spouse_countable_resources",
                "medicaid_ltss_community_spouse_countable_resources_precision_residual",
                has_calc=False,
            )
            if _sp_m_arr is not None:
                sp_lo = _sp_m_arr
        elif sp_reformed:
            (
                sp_lo_nonzero_ok,
                sp_lo_zero_ok,
                _,
                _sp_m_arr,
                sp_preserve_f32,
            ) = _residual_period_match(
                person,
                period,
                "medicaid_ltss_community_spouse_countable_resources",
                "medicaid_ltss_community_spouse_countable_resources_precision_residual",
                has_calc=True,
            )
            if _sp_m_arr is not None:
                sp_lo = _sp_m_arr
        else:
            (
                sp_2p_nz,
                sp_2p_z,
                _,
                _sp_2p_arr,
                sp_2p_pf32,
            ) = _residual_period_match(
                person,
                period,
                "medicaid_ltss_individual_countable_resources",
                "medicaid_ltss_individual_countable_resources_precision_residual",
                has_calc=ind_res_has_calc,
            )
            (
                sp_ext_nz_raw,
                sp_ext_z_raw,
                _,
                _sp_ext_arr,
                sp_ext_pf32_raw,
            ) = _residual_period_match(
                person,
                period,
                "medicaid_ltss_non_delaware_community_spouse_countable_resources",
                "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
                has_calc=ext_sp_has_calc,
            )
            is_2p_mu = person.marital_unit.nb_persons() == 2

            def _mu_other_bool(mask):
                b = np.broadcast_to(np.asarray(mask, dtype=np.int32), state.shape)
                return (person.marital_unit.sum(b) - b) > 0

            sp_ext_nz = (state != states.DE) & sp_ext_nz_raw
            sp_ext_z = (state != states.DE) & sp_ext_z_raw
            sp_ext_pf32 = (state != states.DE) & sp_ext_pf32_raw
            sp_lo_nonzero_ok = where(is_2p_mu, _mu_other_bool(sp_2p_nz), sp_ext_nz)
            sp_lo_zero_ok = where(is_2p_mu, _mu_other_bool(sp_2p_z), sp_ext_z)
            sp_preserve_f32 = where(is_2p_mu, _mu_other_bool(sp_2p_pf32), sp_ext_pf32)
            if _sp_2p_arr is not None or _sp_ext_arr is not None:
                sp_2p_lo = (
                    np.asarray(
                        person.marital_unit.sum(_sp_2p_arr) - _sp_2p_arr,
                        dtype=np.float32,
                    )
                    if _sp_2p_arr is not None
                    else sp_lo
                )
                sp_ext_lo = _sp_ext_arr if _sp_ext_arr is not None else sp_lo
                sp_lo = where(is_2p_mu, sp_2p_lo, sp_ext_lo)
        res_lo_valid = (
            res_lo_nonzero_ok
            & np.isfinite(res_lo)
            & (res_lo != 0.0)
            & (
                np.abs(res_lo.astype(np.float64))
                <= 0.51 * np.spacing(np.abs(resources_f32)).astype(np.float64)
            )
        )
        sp_lo_valid = (
            sp_lo_nonzero_ok
            & np.isfinite(sp_lo)
            & (sp_lo != 0.0)
            & (
                np.abs(sp_lo.astype(np.float64))
                <= 0.51 * np.spacing(np.abs(spouse_resources_f32)).astype(np.float64)
            )
        )

        def _apply_precision_residual(
            val32, lo32, lo_valid, exact_zero=False, preserve_f32=False, exact_f64=None
        ):
            exact64 = val32.astype(np.float64) + lo32.astype(np.float64)
            rounded2 = np.round(exact64, 2)
            snapped = np.where(
                np.abs(exact64 - rounded2) <= 1e-5, rounded2, np.round(exact64, 6)
            )
            p_val = exact_f64 if exact_f64 is not None else val32.astype(np.float64)
            return where(
                lo_valid,
                snapped,
                where(
                    preserve_f32,
                    p_val,
                    where(
                        exact_zero,
                        val32.astype(np.float64),
                        _recover_unique_cent(val32),
                    ),
                ),
            )

        res_formula64 = None
        if np.any(res_preserve_f32):
            _res_src_v = (
                "medicaid_ltss_countable_resources"
                if (agg_res_direct or agg_res_reformed)
                else "medicaid_ltss_individual_countable_resources"
            )
            res_formula64 = _probe_exact_formula64(
                person, period, parameters, _res_src_v, resources_f32
            )
        sp_formula64 = None
        if np.any(sp_preserve_f32):
            if sp_has_direct or sp_reformed:
                sp_formula64 = _probe_exact_formula64(
                    person,
                    period,
                    parameters,
                    "medicaid_ltss_community_spouse_countable_resources",
                    spouse_resources_f32,
                )
            else:
                _is_2p_mu_f = person.marital_unit.nb_persons() == 2
                _sp_ext64 = _probe_exact_formula64(
                    person,
                    period,
                    parameters,
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources",
                    spouse_resources_f32,
                )
                if np.any(_is_2p_mu_f):
                    _ind_raw_f32 = np.asarray(
                        person("medicaid_ltss_individual_countable_resources", period),
                        dtype=np.float32,
                    )
                    _ind64 = _probe_exact_formula64(
                        person,
                        period,
                        parameters,
                        "medicaid_ltss_individual_countable_resources",
                        _ind_raw_f32,
                    )
                    _sp_2p64 = person.marital_unit.sum(_ind64) - _ind64
                    sp_formula64 = where(_is_2p_mu_f, _sp_2p64, _sp_ext64)
                else:
                    sp_formula64 = _sp_ext64

        res_r2 = np.round(resources_f32.astype(np.float64), 2)
        sp_r2 = np.round(spouse_resources_f32.astype(np.float64), 2)
        res_unique_cent = (
            (res_r2.astype(np.float32) == resources_f32)
            & (np.round(res_r2 - 0.01, 2).astype(np.float32) != resources_f32)
            & (np.round(res_r2 + 0.01, 2).astype(np.float32) != resources_f32)
        )
        sp_unique_cent = (
            (sp_r2.astype(np.float32) == spouse_resources_f32)
            & (np.round(sp_r2 - 0.01, 2).astype(np.float32) != spouse_resources_f32)
            & (np.round(sp_r2 + 0.01, 2).astype(np.float32) != spouse_resources_f32)
        )
        res_subcent = (
            0.5 * np.spacing(np.abs(resources_f32)).astype(np.float64) < 0.005
        ) & (res_r2.astype(np.float32) != resources_f32)
        sp_subcent = (
            0.5 * np.spacing(np.abs(spouse_resources_f32)).astype(np.float64) < 0.005
        ) & (sp_r2.astype(np.float32) != spouse_resources_f32)
        batch3_state = (
            (state == states.GA) | (state == states.IN) | (state == states.ID)
        )
        sym_res_f64 = where(res_unique_cent, res_r2, resources_f32.astype(np.float64))
        sym_sp_f64 = where(
            sp_unique_cent, sp_r2, spouse_resources_f32.astype(np.float64)
        )
        res_has_exact_zero = (res_lo_zero_ok & (res_lo == 0.0)) | res_preserve_f32
        sp_has_exact_zero = (sp_lo_zero_ok & (sp_lo == 0.0)) | sp_preserve_f32
        is_batch4_state = (
            (state == states.AZ) | (state == states.TN) | (state == states.NM)
        )
        has_exact_residual = (
            res_lo_valid
            | sp_lo_valid
            | (is_batch4_state & (res_has_exact_zero | sp_has_exact_zero))
        )
        exact_ind_resources64 = _apply_precision_residual(
            resources_f32,
            res_lo,
            res_lo_valid,
            exact_zero=res_lo_zero_ok & (res_lo == 0.0),
            preserve_f32=res_preserve_f32,
            exact_f64=res_formula64,
        )
        # Re-evaluate non-community-spouse eligibility using exact float64
        # resource recovery for Batch 4 states so reformed adds/subtracts
        # cancellation (e.g. $150,000.02 - $148,000.01 = $2,000.01) matches
        # community-spouse precision.
        b4_no_cs_resources64 = where(
            is_batch4_state & (~has_res_cents),
            exact_ind_resources64,
            no_cs_resources64,
        )
        no_community_spouse_eligible = np.round(b4_no_cs_resources64, 6) <= np.round(
            resource_limit64, 6
        )
        float_couple_resources = where(
            res_unique_cent & sp_unique_cent,
            res_r2 + sp_r2,
            where(
                is_batch4_state,
                _recover_unique_cent(resources_f32)
                + _recover_unique_cent(spouse_resources_f32),
                where(
                    batch3_state & (res_subcent | sp_subcent),
                    sym_res_f64 + sym_sp_f64,
                    (resources_f32 + spouse_resources_f32).astype(np.float64),
                ),
            ),
        )
        exact_res_for_sum = where(
            has_res_cents,
            resources_cents / 100.0,
            sym_res_f64,
        )
        exact_sp_for_sum = where(
            has_sp_cents,
            spouse_resources_cents / 100.0,
            sym_sp_f64,
        )
        exact_sp_resources64 = _apply_precision_residual(
            spouse_resources_f32,
            sp_lo,
            sp_lo_valid,
            exact_zero=sp_lo_zero_ok & (sp_lo == 0.0),
            preserve_f32=sp_preserve_f32,
            exact_f64=sp_formula64,
        )
        current_couple_resources = where(
            has_exact_residual,
            where(has_res_cents, resources_cents / 100.0, exact_ind_resources64)
            + where(has_sp_cents, spouse_resources_cents / 100.0, exact_sp_resources64),
            where(
                has_res_cents | has_sp_cents,
                exact_res_for_sum + exact_sp_for_sum,
                float_couple_resources,
            ),
        )
        is_initial_determination = person(
            "medicaid_ltss_is_initial_eligibility_determination", period
        )
        co_prior_award = person("co_medicaid_ltss_prior_csra_award", period)
        la_prior_award = person("la_medicaid_ltss_prior_csra_award", period)
        la_prior_f32 = np.asarray(la_prior_award, dtype=np.float32)
        la_prior_res = np.asarray(
            person("la_medicaid_ltss_prior_csra_award_precision_residual", period),
            dtype=np.float32,
        )
        la_prior_res_ok = (
            (state == states.LA)
            & (~is_initial_determination)
            & (~direct_csra_override_mask)
            & (not csra_reformed)
            & (la_prior_award >= 0)
            & (la_prior_res != 0.0)
            & (
                np.abs(la_prior_res.astype(np.float64))
                <= 16.0 * np.spacing(np.abs(la_prior_f32)).astype(np.float64)
            )
        )
        la_prior64 = np.where(
            la_prior_res_ok,
            la_prior_f32.astype(np.float64) + la_prior_res.astype(np.float64),
            effective_csra64,
        )
        ca_renewal_win = (state == states.CA) & person(
            "ca_medicaid_ltss_is_pre_2026_renewal_transfer_window", period
        )
        ca_hardship_exc = (state == states.CA) & person(
            "ca_medicaid_ltss_transfer_hardship_exception", period
        )
        transfer_cap64 = where(
            ca_renewal_win,
            np.inf,
            where(
                state == states.CO,
                where(
                    co_prior_award >= 0,
                    _recover_cents(co_prior_award),
                    float(p.federal.csra.maximum),
                ),
                where(
                    la_prior_res_ok,
                    la_prior64,
                    effective_csra64,
                ),
            ),
        )
        raw_awaiting_transfer = person(
            "medicaid_ltss_csra_resources_awaiting_transfer", period
        )
        awaiting_transfer_cents = person(
            "medicaid_ltss_csra_resources_awaiting_transfer_cents", period
        )
        has_awaiting_cents = awaiting_transfer_cents >= 0
        awaiting_transfer_raw64 = where(
            has_awaiting_cents,
            awaiting_transfer_cents.astype(np.float64) / 100.0,
            _recover_cents(raw_awaiting_transfer),
        )
        awaiting_transfer = where(
            transfer_window_state,
            np.minimum(
                np.maximum(awaiting_transfer_raw64, 0.0),
                transfer_cap64,
            ),
            0.0,
        )
        # Preserve exact float32 cancellation when either operand exceeds
        # $131,072 (half_ulp >= 0.005) rather than cent-recovering only one
        # side of the subtraction (e.g. $132,000.03 - $130,000.03 = $2,000),
        # while always honoring explicit exact-cent applicant overrides.
        resources_f32 = np.asarray(resources, dtype=np.float32)
        awaiting_f32 = where(
            transfer_window_state,
            np.minimum(
                np.maximum(np.asarray(raw_awaiting_transfer, dtype=np.float32), 0.0),
                np.asarray(transfer_cap64, dtype=np.float32),
            ),
            np.float32(0.0),
        )
        await_r2 = np.round(awaiting_f32.astype(np.float64), 2)
        await_unique_cent = (
            (await_r2.astype(np.float32) == awaiting_f32)
            & (np.round(await_r2 - 0.01, 2).astype(np.float32) != awaiting_f32)
            & (np.round(await_r2 + 0.01, 2).astype(np.float32) != awaiting_f32)
        )
        await_u64 = where(await_unique_cent, await_r2, awaiting_f32.astype(np.float64))

        def _recover_cents_unique(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            unique_cent = (
                (rounded.astype(np.float32) == arr32)
                & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
                & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
            )
            return np.where(unique_cent, rounded, arr64)

        raw_awaiting_f32 = np.asarray(raw_awaiting_transfer, dtype=np.float32)
        await_lo = np.asarray(
            person(
                "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        sim_vars_res = (
            person.simulation.tax_benefit_system.variables
            if getattr(person, "simulation", None) is not None
            else {}
        )
        await_var = sim_vars_res.get("medicaid_ltss_csra_resources_awaiting_transfer")
        await_has_calc = await_var is not None and (
            await_var.get_formula(period) is not None
            or bool(getattr(await_var, "adds", None))
            or bool(getattr(await_var, "subtracts", None))
        )
        (
            await_nonzero_ok,
            await_zero_ok,
            _,
            _await_m_arr,
            await_preserve_f32,
        ) = _residual_period_match(
            person,
            period,
            "medicaid_ltss_csra_resources_awaiting_transfer",
            "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual",
            await_has_calc,
        )
        if _await_m_arr is not None:
            await_lo = _await_m_arr
        await_lo_valid = (
            await_nonzero_ok
            & np.isfinite(await_lo)
            & (await_lo != 0.0)
            & (
                np.abs(await_lo.astype(np.float64))
                <= 0.51 * np.spacing(np.abs(raw_awaiting_f32)).astype(np.float64)
            )
        )
        await_has_exact_zero = (await_zero_ok & (await_lo == 0.0)) | await_preserve_f32
        if np.any(await_preserve_f32):
            await_formula64 = _probe_exact_formula64(
                person,
                period,
                parameters,
                "medicaid_ltss_csra_resources_awaiting_transfer",
                raw_awaiting_f32,
            )
        else:
            await_formula64 = None
        raw_awaiting_exact = where(
            has_awaiting_cents,
            awaiting_transfer_cents.astype(np.float64) / 100.0,
            _apply_precision_residual(
                raw_awaiting_f32,
                await_lo,
                await_lo_valid,
                exact_zero=await_zero_ok & (await_lo == 0.0),
                preserve_f32=await_preserve_f32,
                exact_f64=await_formula64,
            ),
        )
        resources_b4 = where(
            has_res_cents,
            resources64,
            _apply_precision_residual(
                resources_f32,
                res_lo,
                res_lo_valid,
                exact_zero=res_lo_zero_ok & (res_lo == 0.0),
                preserve_f32=res_preserve_f32,
                exact_f64=res_formula64,
            ),
        )
        awaiting_b4 = where(
            transfer_window_state,
            np.minimum(
                np.maximum(raw_awaiting_exact, 0.0),
                transfer_cap64,
            ),
            0.0,
        )
        awaiting_b4_f32 = where(
            transfer_window_state,
            np.minimum(
                np.maximum(raw_awaiting_f32, 0.0),
                np.asarray(transfer_cap64, dtype=np.float32),
            ),
            np.float32(0.0),
        )
        both_unique_b4 = (
            has_res_cents
            | res_lo_valid
            | res_has_exact_zero
            | _is_unique_cent(resources_f32)
        ) & (
            has_awaiting_cents
            | await_lo_valid
            | await_has_exact_zero
            | _is_unique_cent(awaiting_b4_f32)
            | (raw_awaiting_exact >= transfer_cap64)
        )
        # Preserve exact float64 subtraction when TN's transfer cap was
        # reduced by a declined CSRMA (both Case 42 half-cent and symmetric
        # above-$131k awards like $132,000.19 - $130,000.12).
        cap_binds_with_declined = (
            (state == states.TN)
            & (tn_declined_csrma64 > 0.0)
            & (raw_awaiting_exact >= effective_csra64)
        )
        res_cent_exact = has_res_cents | (
            0.5 * np.spacing(np.abs(resources_f32)).astype(np.float64) < 0.005
        )
        await_cent_exact = has_awaiting_cents | (
            0.5 * np.spacing(np.abs(awaiting_f32)).astype(np.float64) < 0.005
        )
        both_cent_injective = res_cent_exact & await_cent_exact
        continuing_applicant_resources = np.maximum(
            where(
                both_unique_b4
                | cap_binds_with_declined
                | has_res_cents
                | has_awaiting_cents
                | has_csra_cents
                | exact_snapshot_active
                | res_lo_valid
                | await_lo_valid
                | (raw_awaiting_exact >= transfer_cap64),
                resources_b4 - awaiting_b4,
                where(
                    both_cent_injective,
                    resources64 - awaiting_transfer,
                    where(
                        res_unique_cent & await_unique_cent,
                        res_r2 - await_r2,
                        resources_f32.astype(np.float64)
                        - awaiting_b4_f32.astype(np.float64),
                    ),
                ),
            ),
            0.0,
        )
        spousal_refusal_state = (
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
            | (state == states.CA)
            | (state == states.NY)
            | (state == states.DC)
        )
        raw_refusal = np.asarray(
            person("medicaid_ltss_community_spouse_refusal_exception", period),
            dtype=bool,
        )
        no_carryforward_refusal_state = (
            (state == states.IA)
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
            | (state == states.CA)
            | (state == states.NY)
            | (state == states.DC)
        )
        if np.any(no_carryforward_refusal_state & raw_refusal):
            sim_ref = getattr(person, "simulation", None)
            ref_has_period_input = False
            ref_has_formula = False
            if sim_ref is not None:
                ref_var = sim_ref.tax_benefit_system.variables.get(
                    "medicaid_ltss_community_spouse_refusal_exception"
                )
                if ref_var is not None and (
                    ref_var.get_formula(period) is not None
                    or getattr(ref_var, "adds", None) is not None
                    or getattr(ref_var, "subtracts", None) is not None
                ):
                    ref_has_formula = True
                ref_h = person.get_holder(
                    "medicaid_ltss_community_spouse_refusal_exception"
                )
                if ref_h is not None:
                    b_name = getattr(sim_ref, "branch_name", "default")
                    ref_has_period_input = period in set(
                        ref_h.get_input_periods(branch_name=b_name)
                    )
            if not ref_has_formula and not ref_has_period_input:
                raw_refusal = where(no_carryforward_refusal_state, False, raw_refusal)
        spousal_refusal_exception = spousal_refusal_state & raw_refusal
        oh_solely_owned = person(
            "oh_medicaid_ltss_solely_owned_countable_resources", period
        )
        b4_refusal_res64 = where(
            has_res_cents,
            resources_cents / 100.0,
            exact_ind_resources64,
        )
        refusal_tested_resources = where(
            (state == states.OH) & (oh_solely_owned >= 0),
            _recover_cents(oh_solely_owned),
            where(is_batch4_state, b4_refusal_res64, resources64),
        )
        # Under 42 USC 1396r-5(c)(2)(B), only combined resources exceeding the
        # statutory CSRA computed under § (f)(2)(A) are attributable to the
        # institutionalized spouse at initial eligibility (see conflict
        # us-tn:medicaid-ltss-declined-csrma-initial-resources); a declined
        # CSRMA only reduces the continuing transfer-window cap (transfer_cap64).
        # 8.281.500.15(A)(1)(d) NMAC: New Mexico pre-MCCA institutionalizations
        # (prior to September 30, 1989) carry $0 CSRA and require attributed
        # countable resources strictly BELOW $2,000 (< $2,000, not <= $2,000)
        # for BOTH applicants (initial) and recipients (continuing).
        nm_pre_mcca = np.zeros_like(is_initial_determination, dtype=bool)
        if np.any(state == states.NM):
            _nm_sim = getattr(person, "simulation", None)
            _nm_bn = getattr(_nm_sim, "branch_name", "default")
            _nm_init_h = (
                _nm_sim.get_holder("medicaid_ltss_is_initial_eligibility_determination")
                if _nm_sim is not None
                else None
            )
            _nm_mk_h = (
                _nm_sim.get_holder("nm_medicaid_ltss_explicit_initial_determination")
                if _nm_sim is not None
                else None
            )
            if _nm_init_h is not None:
                _nm_sel_ord = np.zeros_like(is_initial_determination, dtype=np.int64)
                for _p_in in _nm_init_h.get_input_periods(branch_name=_nm_bn):
                    if _p_in.start >= period.start:
                        continue
                    _p_ord = (
                        _p_in.start.year * 10000
                        + _p_in.start.month * 100
                        + _p_in.start.day
                    )
                    _was_i = np.asarray(
                        _nm_init_h.get_array(_p_in, branch_name=_nm_bn),
                        dtype=bool,
                    )
                    _mk_a = (
                        _nm_mk_h.get_array(_p_in, branch_name=_nm_bn)
                        if _nm_mk_h is not None
                        else None
                    )
                    _valid_i = (
                        _was_i
                        if _mk_a is None
                        else (_was_i & (np.asarray(_mk_a, dtype=np.int64) != 0))
                    )
                    _newer_i = (
                        (state == states.NM)
                        & (~is_initial_determination)
                        & _valid_i
                        & (_p_ord > _nm_sel_ord)
                    )
                    _nm_sel_ord = np.where(_newer_i, _p_ord, _nm_sel_ord)
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_csra import (
                    _resolve_row_carried_pre_1989_flag,
                )

                nm_pre_mcca = (state == states.NM) & (
                    _resolve_row_carried_pre_1989_flag(
                        person,
                        period,
                        "nm_medicaid_ltss_pre_sept_30_1989_institutionalization",
                    )
                    | ((_nm_sel_ord > 0) & (_nm_sel_ord < 19890901))
                )
            else:
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_csra import (
                    _resolve_row_carried_pre_1989_flag,
                )

                nm_pre_mcca = (state == states.NM) & _resolve_row_carried_pre_1989_flag(
                    person,
                    period,
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization",
                )
        # A.A.C. R9-28-410 / AHCCCS EPM MA508: Arizona excludes continuous
        # institutionalizations beginning before September 30, 1989 from the
        # community-spouse resource methodology (CSRD = $0; only the applicant's
        # own countable resources are compared to the standard <= $2,000 limit).
        az_pre_mcca = np.zeros_like(is_initial_determination, dtype=bool)
        if np.any(state == states.AZ):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_csra import (
                _resolve_row_carried_pre_1989_flag,
            )

            _az_sim = getattr(person, "simulation", None)
            _az_bn = getattr(_az_sim, "branch_name", "default")
            _az_init_h = (
                _az_sim.get_holder("medicaid_ltss_is_initial_eligibility_determination")
                if _az_sim is not None
                else None
            )
            _az_mk_h = (
                _az_sim.get_holder("nm_medicaid_ltss_explicit_initial_determination")
                if _az_sim is not None
                else None
            )
            if _az_init_h is not None:
                _az_sel_ord = np.zeros_like(is_initial_determination, dtype=np.int64)
                for _p_in in _az_init_h.get_input_periods(branch_name=_az_bn):
                    if _p_in.start >= period.start:
                        continue
                    _p_ord = (
                        _p_in.start.year * 10000
                        + _p_in.start.month * 100
                        + _p_in.start.day
                    )
                    _was_i = np.asarray(
                        _az_init_h.get_array(_p_in, branch_name=_az_bn),
                        dtype=bool,
                    )
                    _mk_a = (
                        _az_mk_h.get_array(_p_in, branch_name=_az_bn)
                        if _az_mk_h is not None
                        else None
                    )
                    _valid_i = (
                        _was_i
                        if _mk_a is None
                        else (_was_i & (np.asarray(_mk_a, dtype=np.int64) != 0))
                    )
                    _newer_i = (
                        (state == states.AZ)
                        & (~is_initial_determination)
                        & _valid_i
                        & (_p_ord > _az_sel_ord)
                    )
                    _az_sel_ord = np.where(_newer_i, _p_ord, _az_sel_ord)
                az_pre_mcca = (state == states.AZ) & (
                    _resolve_row_carried_pre_1989_flag(
                        person,
                        period,
                        "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                    )
                    | ((_az_sel_ord > 0) & (_az_sel_ord < 19890901))
                )
            else:
                az_pre_mcca = (state == states.AZ) & _resolve_row_carried_pre_1989_flag(
                    person,
                    period,
                    "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                )
        csra_initial64 = where(
            exact_snapshot_active,
            exact_snapshot_csra64,
            where(is_batch4_state | b4_csra_exact_mask, csra_u64, csra64),
        )
        initial_limit64 = csra_initial64 + ak_additional_csra64 + resource_limit64
        # Candidate: us-nd:medicaid-ltss-csra-strict-less-than
        # Federal 42 U.S.C. § 1396r-5(c)(2)(B) makes the initial resource boundary
        # inclusive (combined <= CSRA + individual limit), governing over North
        # Dakota N.D. Admin. Code § 75-02-02.1-24(5)'s strict "<" wording.
        # New York (18 NYCRR § 360-4.8; 03 OMM/ADM-1 p. 10; 91 ADM-17 p. 9):
        # qualifying incurred medical bills (including institutional nursing
        # facility care supplied as medicaid_ltss_cost_of_care, excluding
        # acute inpatient stays) offset excess countable resources over NY's
        # resource standard; the portion consumed against excess resources is
        # removed identically from NAMI/spenddown offsets in
        # is_medicaid_ltss_income_eligible.
        ny_is_hosp_res = np.asarray(
            person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
        )
        ny_inc_fac_f32 = np.asarray(
            max_(person("medicaid_ltss_incurred_facility_care_expenses", period), 0),
            dtype=np.float32,
        )
        ny_inc_fac_res = np.asarray(
            person(
                "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        ny_inc_fac_res64 = np.where(
            state == states.NY,
            np.where(
                ny_inc_fac_res != 0.0,
                ny_inc_fac_f32.astype(np.float64) + ny_inc_fac_res.astype(np.float64),
                _recover_cents(ny_inc_fac_f32),
            ),
            0.0,
        )
        ny_coc_res64 = np.where(
            (state == states.NY) & (~ny_is_hosp_res),
            _recover_cents(max_(person("medicaid_ltss_cost_of_care", period), 0)),
            0.0,
        )
        ny_fac_res64 = np.where(ny_inc_fac_res64 > 0.0, ny_inc_fac_res64, ny_coc_res64)
        ny_mn_exp_f32 = np.asarray(
            max_(person("medicaid_ltss_medically_needy_expenses", period), 0),
            dtype=np.float32,
        )
        ny_mn_exp_res = np.asarray(
            person("medicaid_ltss_medically_needy_expenses_precision_residual", period),
            dtype=np.float32,
        )
        ny_mn_exp_res64 = where(
            state == states.NY,
            np.where(
                ny_mn_exp_res != 0.0,
                ny_mn_exp_f32.astype(np.float64) + ny_mn_exp_res.astype(np.float64),
                _recover_cents(ny_mn_exp_f32),
            ),
            0.0,
        )
        ny_unpaid_bills64 = ny_fac_res64 + ny_mn_exp_res64
        ordinary_initial_eligible = np.where(
            nm_pre_mcca,
            np.round(continuing_applicant_resources, 6) < np.round(resource_limit64, 6),
            np.where(
                az_pre_mcca,
                np.round(continuing_applicant_resources, 6)
                <= np.round(resource_limit64, 6),
                np.round(
                    np.maximum(current_couple_resources - ny_unpaid_bills64, 0.0), 6
                )
                <= np.round(initial_limit64, 6),
            ),
        )
        refusal_initial_ok = np.where(
            nm_pre_mcca,
            np.round(refusal_tested_resources, 6) < np.round(resource_limit64, 6),
            np.round(np.maximum(refusal_tested_resources - ny_unpaid_bills64, 0.0), 6)
            <= np.round(resource_limit64, 6),
        )
        mi_existing_ssi_exc = (state == states.MI) & person(
            "mi_medicaid_ltss_existing_ssi_related_recipient_exception", period
        )
        mi_in_presumed_period = (state == states.MI) & person(
            "mi_medicaid_ltss_in_presumed_asset_eligible_period", period
        )
        # California (W&I Code § 14006.2; ACWDL 90-01 § 50490.3 p. 100 &
        # § 50490.5 p. 102; 42 U.S.C. § 1396r-5(c)(3)(C)):
        # - Approved undue-hardship determination (ca_hardship_exc) covers BOTH
        #   initial eligibility (inaccessible spousal/joint assets) and the
        #   transfer window.
        # - For continuing community-spouse eligibility when application-month
        #   snapshot facts are unavailable (neither application snapshot nor an
        #   explicit CSRA override/award was provided — a first-stay snapshot
        #   alone is NOT evidence of California's application-date CSRA under
        #   ACWDL 90-01 § 50490.5 p. 102) and awaiting-transfer is claimed, fail
        #   closed rather than issuing a definitive result on a $0 snapshot.
        ca_app_snap_chk = person(
            "ca_medicaid_ltss_couple_countable_resources_at_application", period
        )
        ca_app_snap_cents_chk = person(
            "ca_medicaid_ltss_couple_countable_resources_at_application_cents", period
        )
        ca_csra_ov_chk = person("medicaid_ltss_csra_override", period)
        ca_has_explicit_snap = (
            (ca_app_snap_chk >= 0)
            | (ca_app_snap_cents_chk >= 0)
            | (ca_csra_ov_chk >= 0)
            | direct_csra_override_mask
        )
        ca_missing_cont_snap = (
            (state == states.CA)
            & (~is_initial_determination)
            & (~ca_renewal_win)
            & (~ca_has_explicit_snap)
            & (awaiting_transfer_raw64 > 0.0)
        )
        initial_community_spouse_eligible = (
            ordinary_initial_eligible
            | (spousal_refusal_exception & refusal_initial_ok)
            | mi_existing_ssi_exc
            | ca_hardship_exc
        )
        continuing_ok = (~ca_missing_cont_snap) & np.where(
            nm_pre_mcca,
            np.round(continuing_applicant_resources, 6) < np.round(resource_limit64, 6),
            np.round(
                np.maximum(continuing_applicant_resources - ny_unpaid_bills64, 0.0),
                6,
            )
            <= np.round(resource_limit64, 6),
        )
        community_spouse_eligible = (assistance_unit_size == 1) & where(
            is_initial_determination,
            initial_community_spouse_eligible,
            mi_in_presumed_period | ca_hardship_exc | continuing_ok,
        )
        start_year = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_year", period
        )
        start_month = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_month", period
        )
        onset = start_year * 100 + start_month
        valid_onset = (
            (start_year >= 1)
            & (start_month >= 1)
            & (start_month <= 12)
            & (onset <= period.start.year * 100 + period.start.month)
        )
        # WAC 182-513-1355(2)(a) counts one-half of the sum of applicant-sole
        # resources and the full joint balance, excluding spouse-sole resources. This
        # rule continues for pre-1989 periods at redeterminations as well.
        solely_owned = person(
            "wa_medicaid_ltss_solely_owned_countable_resources", period
        )
        jointly_owned = person(
            "wa_medicaid_ltss_jointly_owned_countable_resources", period
        )
        ownership_facts_valid = (solely_owned >= 0) & (jointly_owned >= 0)
        pre_1989_resources = (
            solely_owned + jointly_owned
        ) * p.wa.csra.pre_1989_resource_share
        community_spouse_eligible = where(
            (state == states.WA) & (onset < p.wa.csra.maximum_regime_start),
            (assistance_unit_size == 1)
            & ownership_facts_valid
            & (pre_1989_resources <= resource_limit),
            community_spouse_eligible,
        ) & ((state != states.WA) | valid_onset)
        # 8.281.500.15(A) NMAC strict < $2,000 limit applies to currently
        # married pre-MCCA institutional applicants/recipients, including those
        # whose spouse is institutionalized at a different facility (no community
        # spouse). A widowed/unmarried continuing recipient reverts to the
        # standard <= $2,000 individual limit under 8.281.500.11 NMAC.
        nm_pre_mcca_no_cs = (
            (state == states.NM)
            & (
                (person.marital_unit.nb_persons() >= 2)
                | (
                    (person.family.nb_persons() == 1)
                    & person.family("is_married", period.this_year)
                )
                | person("nm_medicaid_ltss_is_married", period)
            )
            & (
                person("nm_medicaid_ltss_pre_sept_30_1989_institutionalization", period)
                | nm_pre_mcca
            )
        )
        no_community_spouse_eligible = where(
            nm_pre_mcca_no_cs,
            np.round(b4_no_cs_resources64, 6) < np.round(resource_limit64, 6),
            no_community_spouse_eligible,
        )
        # ARSD 67:46:05:42(4), OK/KY/AR pre-1989 rules & 42 USC 1396r-5
        # effective-date note: continuous stays beginning before September 30,
        # 1989 test only the applicant's own countable resources against the
        # individual limit.
        ny_ind_after_bills_ok = where(
            (state == states.NY) & (ny_unpaid_bills64 > 0.0),
            np.round(np.maximum(resources64 - ny_unpaid_bills64, 0.0), 6)
            <= np.round(resource_limit64, 6),
            no_community_spouse_eligible,
        )
        community_spouse_eligible = where(
            sd_pre_1989
            | ok_pre_1989
            | ky_pre_1989
            | ar_pre_1989
            | ia_pre_1989
            | nv_pre_1989
            | sc_pre_1989
            | wy_pre_1989
            | va_pre_1989
            | pa_pre_1989
            | mi_pre_1989
            | wi_pre_1989
            | ri_pre_1989
            | la_pre_1989
            | wv_pre_1989
            | md_pre_1989
            | nc_pre_1989
            | ks_pre_1989
            | ne_pre_1989
            | ut_pre_1989
            | mt_pre_1989
            | nd_pre_1989
            | ma_pre_1989
            | mn_pre_1989
            | mo_pre_1989
            | ct_pre_1989
            | il_pre_1989
            | me_pre_1989
            | nh_pre_1989
            | vt_pre_1989
            | hi_pre_1989
            | ca_pre_1989
            | ny_pre_1989
            | dc_pre_1989,
            (assistance_unit_size == 1) & ny_ind_after_bills_ok,
            community_spouse_eligible,
        )
        # 477 Neb. Admin. Code ch. 24 § 001.02B4 vs. ch. 26 § 003.03(D):
        # For spouses living apart and both in a specified institutional living
        # arrangement (ch. 24 § 001.02B4, default), combined countable resources
        # must be strictly below $8,000 AND each spouse is evaluated individually
        # against the $4,000 standard (so [$4,001, $3,998] returns [False, True],
        # while [$4,000, $4,000] fails < $8,000 for both). When a couple
        # transitions out of spousal impoverishment coverage under ch. 26
        # § 003.03(D) (ne_medicaid_ltss_exiting_spousal_impoverishment), both
        # spouses must have <= $4,000 (allowing [$4,000, $4,000], failing
        # [$4,000, $4,001] and [$4,001, $3,998] for both).
        ne_setting_res = person("medicaid_ltss_setting", period)
        ne_both_inst = (
            (state == states.NE)
            & (person.marital_unit.nb_persons() == 2)
            & (~has_community_spouse)
            & (
                person.marital_unit.sum(
                    ne_setting_res == ne_setting_res.possible_values.INSTITUTIONAL
                )
                == 2
            )
        )
        ne_exiting_si = person.marital_unit.any(
            np.asarray(
                person("ne_medicaid_ltss_exiting_spousal_impoverishment", period),
                dtype=bool,
            )
        )
        ne_combined_res64 = person.marital_unit.sum(resources64)
        ne_combined_cap64 = 2.0 * resource_limit64
        ne_both_inst_ok = where(
            ne_exiting_si,
            person.marital_unit.all(no_community_spouse_eligible),
            no_community_spouse_eligible
            & (np.round(ne_combined_res64, 6) < np.round(ne_combined_cap64, 6)),
        )
        no_community_spouse_eligible = where(
            ne_both_inst,
            ne_both_inst_ok,
            no_community_spouse_eligible,
        )
        # 42 C.F.R. § 435.602(a)(2)(iv) & CMS MACPro Non-MAGI Implementation
        # Guide p. 5: where Missouri uses the federal same-room couple option
        # (mo_medicaid_ltss_spouses_share_same_room) for two categorically
        # eligible ABD institutional spouses, preserve the more advantageous
        # 42 C.F.R. § 435.602(a)(2)(iv) & CMS MACPro Non-MAGI Implementation
        # Guide p. 5: where Missouri uses the federal same-room couple option
        # (mo_medicaid_ltss_spouses_share_same_room) for TWO categorically
        # eligible institutionalized ABD spouses, evaluate the pooled couple
        # total symmetrically across both spouses and preserve the more
        # advantageous individual resource budget ($6,295.50) ONLY when
        # individual balances are explicitly verified/consistent with the
        # pooled total (never treating omitted individual inventories as $0).
        # Where only one spouse is categorically eligible, evaluate that
        # eligible spouse individually using their own verified individual
        # balance when supplied (falling back to resources64 only when omitted).
        mo_both_elig_inst = (
            person.marital_unit.sum(
                (ne_setting_res == ne_setting_res.possible_values.INSTITUTIONAL)
                & (pathway != pathways.UNMODELED)
            )
            == 2
        )
        mo_same_room_cpl_mask = (
            (state == states.MO)
            & (assistance_unit_size == 2)
            & (person.marital_unit.nb_persons() == 2)
            & (~has_community_spouse)
            & person.marital_unit("mo_medicaid_ltss_spouses_share_same_room", period)
            & mo_both_elig_inst
        )
        mo_ind_f32 = np.asarray(
            person("medicaid_ltss_individual_countable_resources", period),
            dtype=np.float32,
        )
        mo_ind_res = np.asarray(
            person(
                "medicaid_ltss_individual_countable_resources_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        mo_ind_res_valid = (mo_ind_res != 0.0) & (
            np.abs(mo_ind_res.astype(np.float64))
            <= 16.0 * np.spacing(np.abs(mo_ind_f32)).astype(np.float64)
        )
        ind_res64 = np.where(
            mo_ind_res_valid,
            mo_ind_f32.astype(np.float64) + mo_ind_res.astype(np.float64),
            np.where(
                np.abs(mo_ind_f32) <= 131072.0,
                np.round(mo_ind_f32.astype(np.float64), 2),
                mo_ind_f32.astype(np.float64),
            ),
        )
        couple_ind_sum64 = person.marital_unit.sum(ind_res64)
        mo_has_own_ind = ind_res64 > 0.0
        sim_mo_res = getattr(person, "simulation", None)
        if sim_mo_res is not None and np.any(state == states.MO):
            bn_mo_res = getattr(sim_mo_res, "branch_name", "default")
            ind_h_mo = person.get_holder("medicaid_ltss_individual_countable_resources")
            _mo_auto_co = bool(
                getattr(
                    sim_mo_res.tax_benefit_system,
                    "auto_carry_over_input_variables",
                    True,
                )
            )
            ind_in_ps_mo = (
                set(ind_h_mo.get_input_periods(branch_name=bn_mo_res))
                if ind_h_mo is not None
                else set()
            )
            # Batch 13 R14 P1 #6: match Core's exact governing input-period
            # precedence (`Simulation._calculate_variable`): if exact `period`
            # is stored in `ind_in_ps_mo`, ONLY `{period}` governs (a wider
            # superseded compound write like `month:2026-05:3` is ignored by
            # Core and must NOT mark omitted rows in `period` as verified).
            # Otherwise, under auto-carry-over, select the single latest prior
            # input period using Core's `(ip.unit == MONTH, ip.start, ip.stop)`
            # tie-breaker.
            if period in ind_in_ps_mo:
                _eff_ind_ps = {period}
            elif _mo_auto_co:
                _prior_ind_ps = [ip for ip in ind_in_ps_mo if ip.start <= period.start]
                if _prior_ind_ps:
                    _gov_ind_p = max(
                        _prior_ind_ps,
                        key=lambda ip: (ip.unit == MONTH, ip.start, ip.stop),
                    )
                    _eff_ind_ps = {_gov_ind_p}
                else:
                    _eff_ind_ps = set()
            else:
                _eff_ind_ps = set()
            if _eff_ind_ps:
                # Batch 13 R13 P1 #8: only treat a runtime set_input call as
                # verifying all rows when its period is the actual governing
                # effective period for `period` (never letting a superseded May
                # write verify a missing July inventory).
                _rt_ind_all = False
                cur_mo_s = sim_mo_res
                seen_mo_s = set()
                while cur_mo_s is not None and id(cur_mo_s) not in seen_mo_s:
                    seen_mo_s.add(id(cur_mo_s))
                    _rt_set = getattr(cur_mo_s, "_ltss_ind_res_set_inputs", None)
                    if isinstance(_rt_set, set):
                        for _rbn, _rp in _rt_set:
                            if _rbn in (bn_mo_res, "default") and _rp in _eff_ind_ps:
                                _rt_ind_all = True
                                break
                    if _rt_ind_all or getattr(
                        cur_mo_s, "_ltss_ssdi_fork_initialized", False
                    ):
                        break
                    cur_mo_s = getattr(cur_mo_s, "parent_branch", None)
                if _rt_ind_all:
                    mo_has_own_ind = np.ones(person.count, dtype=bool)
                else:
                    sit_mo = getattr(sim_mo_res, "situation_input", None)
                    sit_ppl_mo = (
                        sit_mo.get("people", {}) if isinstance(sit_mo, dict) else {}
                    )
                    bldr_ind_map = getattr(
                        sim_mo_res, "_ltss_builder_ind_res_input", None
                    )
                    if not sit_ppl_mo and isinstance(bldr_ind_map, dict):
                        sit_ppl_mo = {
                            pid: {"medicaid_ltss_individual_countable_resources": val}
                            for pid, val in bldr_ind_map.items()
                        }
                    pids_mo = list(getattr(person, "ids", ()))
                    if sit_ppl_mo and len(pids_mo) == person.count:
                        from policyengine_core import periods as _pe_mo_p

                        _mo_del_ind_ps = set()
                        _mo_del_all = False
                        _cur_md_s = sim_mo_res
                        _seen_md_s = set()
                        while _cur_md_s is not None and id(_cur_md_s) not in _seen_md_s:
                            _seen_md_s.add(id(_cur_md_s))
                            _md_set = getattr(
                                _cur_md_s, "_ltss_ind_res_deleted_periods", None
                            )
                            if isinstance(_md_set, set):
                                for _d_bn, _d_p in _md_set:
                                    if _d_bn in (bn_mo_res, "default"):
                                        if _d_p is None:
                                            _mo_del_all = True
                                        else:
                                            _mo_del_ind_ps.add(_d_p)
                            if getattr(_cur_md_s, "_ltss_ssdi_fork_initialized", False):
                                break
                            _cur_md_s = getattr(_cur_md_s, "parent_branch", None)
                        exp_ind_m = np.zeros(person.count, dtype=bool)
                        for _idx_m, _pid_m in enumerate(pids_mo):
                            if _mo_del_all:
                                continue
                            _pd_m = sit_ppl_mo.get(_pid_m)
                            if not isinstance(_pd_m, dict):
                                continue
                            _raw_ind_v = _pd_m.get(
                                "medicaid_ltss_individual_countable_resources"
                            )
                            if _raw_ind_v is None:
                                continue
                            if isinstance(_raw_ind_v, dict):
                                _best_p = None
                                _best_v = None
                                _has_exact_p = False
                                for _pk_s, _pv_s in _raw_ind_v.items():
                                    if _pv_s is None:
                                        continue
                                    try:
                                        _pk_o = _pe_mo_p.period(_pk_s)
                                    except Exception:
                                        continue
                                    if (
                                        _pk_o in _mo_del_ind_ps
                                        or _pk_o not in ind_in_ps_mo
                                    ):
                                        continue
                                    if (
                                        _pk_o.start <= period.start
                                        and _pk_o.stop >= period.stop
                                    ):
                                        exp_ind_m[_idx_m] = True
                                        _has_exact_p = True
                                        break
                                    elif _mo_auto_co and _pk_o.start <= period.start:
                                        exp_ind_m[_idx_m] = True
                                        if (
                                            _best_p is None
                                            or _pk_o.start > _best_p.start
                                        ):
                                            _best_p = _pk_o
                                            _best_v = _pv_s
                                if (
                                    not _has_exact_p
                                    and _best_p is not None
                                    and _best_v is not None
                                ):
                                    try:
                                        ind_res64 = ind_res64.copy()
                                        ind_res64[_idx_m] = max(float(_best_v), 0.0)
                                    except Exception:
                                        pass
                            else:
                                exp_ind_m[_idx_m] = True
                        mo_has_own_ind = mo_has_own_ind | exp_ind_m
                        couple_ind_sum64 = person.marital_unit.sum(ind_res64)
                    else:
                        mo_has_own_ind = np.ones(person.count, dtype=bool)
        mo_pooled_res64 = np.maximum(
            person.marital_unit.max(resources64), couple_ind_sum64
        )
        mo_cpl_pooled_ok = np.round(mo_pooled_res64, 6) <= np.round(resource_limit64, 6)
        mo_ind_res_verified = mo_has_own_ind & (
            np.round(couple_ind_sum64, 6) >= np.round(mo_pooled_res64, 6)
        )
        mo_ind_res_ok = mo_ind_res_verified & (
            np.round(ind_res64, 6) <= np.round(float(p.mo.resources.individual), 6)
        )
        no_community_spouse_eligible = where(
            mo_same_room_cpl_mask,
            mo_cpl_pooled_ok | mo_ind_res_ok,
            no_community_spouse_eligible,
        )
        # Single eligible ABD spouse paired with a categorically ineligible
        # same-room spouse (assistance_unit_size == 2): evaluate the eligible
        # spouse individually using their own verified individual balance when
        # present (falling back to resources64 only when omitted).
        mo_single_elig_in_cpl = (
            (state == states.MO)
            & (assistance_unit_size == 2)
            & (person.marital_unit.nb_persons() == 2)
            & (~has_community_spouse)
            & (~mo_both_elig_inst)
            & (pathway != pathways.UNMODELED)
        )
        mo_single_tested_res64 = where(mo_has_own_ind, ind_res64, resources64)
        no_community_spouse_eligible = where(
            mo_single_elig_in_cpl,
            np.round(mo_single_tested_res64, 6)
            <= np.round(float(p.mo.resources.individual), 6),
            no_community_spouse_eligible,
        )
        # Approved CT-20-0003 p. 12 & p. 37: same-room institutional spouses
        # apply ONE coherent living-arrangement budget (individual OR couple)
        # across pathway, income, and resource tests so incompatible budgets
        # are never mixed.
        ct_cpl_res_mask = (
            (state == states.CT)
            & (assistance_unit_size == 2)
            & (~has_community_spouse)
            & (person.marital_unit.nb_persons() == 2)
            & (
                person.marital_unit.sum(
                    ne_setting_res == ne_setting_res.possible_values.INSTITUTIONAL
                )
                == 2
            )
        )
        if np.any(ct_cpl_res_mask):
            from policyengine_us.tools.ltss_mn_inputs import (
                compute_ct_same_room_budgets64,
            )

            ct_res_b = compute_ct_same_room_budgets64(person, period, parameters)
            no_community_spouse_eligible = where(
                ct_cpl_res_mask,
                where(
                    ct_res_b["ct_choose_ind"],
                    ct_res_b["ct_ind_res_ok"],
                    no_community_spouse_eligible,
                ),
                no_community_spouse_eligible,
            )
        # Approved ME-19-0001 p. 11 & 10-144 C.M.R. ch. 332 § 14-4: same-room
        # institutional spouses preserve their favorable individual resource
        # budget ($2,000 + up to $8,000 qualifying savings) if the couple
        # budget fails.
        me_cpl_res_mask = (
            (state == states.ME)
            & (assistance_unit_size == 2)
            & (~has_community_spouse)
            & (person.marital_unit.nb_persons() == 2)
            & (
                person.marital_unit.sum(
                    ne_setting_res == ne_setting_res.possible_values.INSTITUTIONAL
                )
                == 2
            )
        )
        if np.any(me_cpl_res_mask):
            from policyengine_us.tools.ltss_mn_inputs import (
                compute_me_same_room_budgets64,
            )

            me_res_b = compute_me_same_room_budgets64(person, period, parameters)
            no_community_spouse_eligible = where(
                me_cpl_res_mask,
                where(
                    me_res_b["me_choose_ind"],
                    me_res_b["me_ind_res_ok"],
                    me_res_b["me_cpl_res_ok"],
                ),
                no_community_spouse_eligible,
            )
        # 89 Ill. Adm. Code §§ 120.61(d), 120.382, 120.384(c), 42 CFR
        # § 435.831(g)(1), & IDHS PM 15-04-01: Illinois permits resource
        # spenddown (for single, couple, and community-spouse cases), applying
        # eligible incurred medical bills + non-acute projected Medicaid-rate
        # institutional care FIRST to any income spenddown obligation and ONCE
        # to excess countable resources, and excludes previously used resources
        # from countable resources in subsequent months until redetermination or
        # reapplication (§ 120.384(c)).
        if np.any(state == states.IL):
            from policyengine_us.tools.ltss_mn_inputs import (
                _b14_ind_res_row64,
                compute_il_same_room_budgets64,
                compute_il_spenddown_excess64,
            )

            def _il_with_r64(val_a, res_a):
                v32 = np.asarray(val_a, dtype=np.float32)
                r32 = np.asarray(res_a, dtype=np.float32)
                return np.where(
                    r32 != 0.0,
                    np.maximum(v32.astype(np.float64) + r32.astype(np.float64), 0.0),
                    _recover_cents(np.maximum(v32, 0.0)),
                )

            def _il_month_rem_exp64(p_eval):
                is_h_m = np.asarray(
                    person("medicaid_ltss_is_hospital_inpatient", p_eval), dtype=bool
                )
                coc_mk_m = np.asarray(
                    person("medicaid_ltss_cost_of_care_explicit_marker", p_eval),
                    dtype=bool,
                )
                coc_m = np.where(
                    coc_mk_m,
                    _il_with_r64(
                        person("medicaid_ltss_cost_of_care", p_eval),
                        person("medicaid_ltss_cost_of_care_precision_residual", p_eval),
                    ),
                    0.0,
                )
                # 89 Ill. Adm. Code § 120.61(d)(1)-(4): Illinois allows the
                # facility private-pay projection to offset resource spenddown
                # (federal 42 C.F.R. § 435.831(g)(1)'s Medicaid-rate restriction
                # applies to deductions from income, not resource spenddown).
                il_priv_m = _il_with_r64(
                    person("il_medicaid_ltss_private_pay_facility_rate", p_eval),
                    person(
                        "il_medicaid_ltss_private_pay_facility_rate_precision_residual",
                        p_eval,
                    ),
                )
                proj_m = np.where(is_h_m, 0.0, np.maximum(coc_m, il_priv_m))
                inc_fac_m = _il_with_r64(
                    person("medicaid_ltss_incurred_facility_care_expenses", p_eval),
                    person(
                        "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                        p_eval,
                    ),
                )
                fac_m = np.where(inc_fac_m > 0.0, inc_fac_m, proj_m)
                mn_exp_m = _il_with_r64(
                    person("medicaid_ltss_medically_needy_expenses", p_eval),
                    person(
                        "medicaid_ltss_medically_needy_expenses_precision_residual",
                        p_eval,
                    ),
                )
                inc_ex_m, is_cpl_m = compute_il_spenddown_excess64(
                    person, p_eval, parameters
                )
                tot_off_m = np.where(
                    is_cpl_m,
                    person.marital_unit.sum(fac_m) + person.marital_unit.sum(mn_exp_m),
                    fac_m + mn_exp_m,
                )
                return np.maximum(tot_off_m - inc_ex_m, 0.0), is_cpl_m

            il_rem_exp_r, il_is_cpl_r = _il_month_rem_exp64(period)

            # 89 Ill. Adm. Code § 120.384(c): walk prior months back to the most
            # recent redetermination/reapplication (up to 11 prior months in the
            # same calendar/continuous spell) to carry forward used-resource
            # disregards satisfied by earlier resource spenddowns.
            il_prior_used_res64 = np.zeros(person.count, dtype=np.float64)
            sim_il_r = getattr(person, "simulation", None)
            il_is_redet_cur = np.asarray(
                person("il_medicaid_ltss_is_redetermination_or_reapplication", period),
                dtype=bool,
            )
            if sim_il_r is not None and np.any((state == states.IL) & ~il_is_redet_cur):
                bn_il_r = getattr(sim_il_r, "branch_name", "default")
                exp_h_il = person.get_holder("medicaid_ltss_medically_needy_expenses")
                coc_h_il = person.get_holder("medicaid_ltss_cost_of_care")
                fac_h_il = person.get_holder(
                    "medicaid_ltss_incurred_facility_care_expenses"
                )
                priv_h_il = person.get_holder(
                    "il_medicaid_ltss_private_pay_facility_rate"
                )
                exp_ps_il = (
                    set(exp_h_il.get_input_periods(branch_name=bn_il_r))
                    if exp_h_il is not None
                    else set()
                )
                coc_ps_il = (
                    set(coc_h_il.get_input_periods(branch_name=bn_il_r))
                    if coc_h_il is not None
                    else set()
                )
                fac_ps_il = (
                    set(fac_h_il.get_input_periods(branch_name=bn_il_r))
                    if fac_h_il is not None
                    else set()
                )
                priv_ps_il = (
                    set(priv_h_il.get_input_periods(branch_name=bn_il_r))
                    if priv_h_il is not None
                    else set()
                )
                active_hist = (state == states.IL) & ~il_is_redet_cur
                # Collect prior months chronologically from earliest continuous
                # month since redetermination up to period - 1.
                prior_months = []
                for k_back in range(1, 12):
                    p_prev = period.offset(-k_back, "month")
                    if p_prev.start.year < 2025:
                        break
                    prev_set = person("medicaid_ltss_setting", p_prev)
                    if not np.any(
                        active_hist
                        & (prev_set == ne_setting_res.possible_values.INSTITUTIONAL)
                    ):
                        break
                    prior_months.append(p_prev)
                    if np.all(
                        np.asarray(
                            person(
                                "il_medicaid_ltss_is_redetermination_or_reapplication",
                                p_prev,
                            ),
                            dtype=bool,
                        )[active_hist]
                    ):
                        break
                prior_months.reverse()
                used_acc = np.zeros(person.count, dtype=np.float64)
                for p_prev in prior_months:
                    prev_redet = np.asarray(
                        person(
                            "il_medicaid_ltss_is_redetermination_or_reapplication",
                            p_prev,
                        ),
                        dtype=bool,
                    )
                    used_acc = np.where(prev_redet, 0.0, used_acc)
                    if (
                        p_prev not in exp_ps_il
                        and p_prev not in coc_ps_il
                        and p_prev not in fac_ps_il
                        and p_prev not in priv_ps_il
                    ):
                        continue
                    prev_set = person("medicaid_ltss_setting", p_prev)
                    in_prev = active_hist & (
                        prev_set == ne_setting_res.possible_values.INSTITUTIONAL
                    )
                    if not np.any(in_prev):
                        continue
                    prev_rem_exp, prev_is_cpl = _il_month_rem_exp64(p_prev)
                    prev_ind_res = _b14_ind_res_row64(person, p_prev, sim_il_r, bn_il_r)
                    prev_res = np.where(
                        prev_is_cpl,
                        person.marital_unit.sum(prev_ind_res),
                        prev_ind_res,
                    )
                    prev_lim = float(
                        parameters(
                            p_prev
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.il.resources.individual
                    )
                    prev_has_cs = np.asarray(
                        person("medicaid_ltss_has_community_spouse", p_prev), dtype=bool
                    )
                    prev_is_init = np.asarray(
                        person(
                            "medicaid_ltss_is_initial_eligibility_determination",
                            p_prev,
                        ),
                        dtype=bool,
                    )
                    prev_csra = _recover_cents(
                        max_(person("medicaid_ltss_csra", p_prev), 0)
                    )
                    prev_sp_res = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_community_spouse_countable_resources",
                                p_prev,
                            ),
                            0,
                        )
                    )
                    prev_await = _recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_csra_resources_awaiting_transfer", p_prev
                            ),
                            0,
                        )
                    )
                    prev_couple_res = prev_ind_res + prev_sp_res
                    prev_cont_res = np.maximum(
                        prev_ind_res - np.minimum(prev_await, prev_csra), 0.0
                    )
                    prev_cs_ex = np.where(
                        prev_is_init,
                        np.maximum(
                            prev_couple_res - used_acc - (prev_csra + prev_lim), 0.0
                        ),
                        np.maximum(prev_cont_res - used_acc - prev_lim, 0.0),
                    )
                    prev_ex = np.where(
                        prev_has_cs,
                        prev_cs_ex,
                        np.maximum(prev_res - used_acc - prev_lim, 0.0),
                    )
                    prev_met = (
                        in_prev
                        & (prev_ex > 0.0)
                        & (np.round(prev_ex, 6) <= np.round(prev_rem_exp, 6))
                    )
                    used_acc = np.where(prev_met, used_acc + prev_ex, used_acc)
                il_prior_used_res64 = np.where(active_hist, used_acc, 0.0)

            il_cur_b = compute_il_same_room_budgets64(
                person, period, parameters, prior_used_res64=il_prior_used_res64
            )

            il_tested_res_no_cs = np.where(
                il_cur_b["il_choose_ind"],
                il_cur_b["il_ind_res64"],
                resources64,
            )
            il_res_ex_single = np.maximum(
                il_tested_res_no_cs - il_prior_used_res64 - resource_limit64, 0.0
            )
            no_community_spouse_eligible = where(
                state == states.IL,
                np.where(
                    il_cur_b["il_choose_ind"],
                    np.round(il_res_ex_single, 6) <= np.round(il_rem_exp_r, 6),
                    no_community_spouse_eligible
                    | (np.round(il_res_ex_single, 6) <= np.round(il_rem_exp_r, 6)),
                ),
                no_community_spouse_eligible,
            )
            il_res_ex_cs = where(
                is_initial_determination,
                np.maximum(
                    current_couple_resources
                    - il_prior_used_res64
                    - (csra64 + resource_limit64),
                    0.0,
                ),
                np.maximum(
                    continuing_applicant_resources
                    - il_prior_used_res64
                    - resource_limit64,
                    0.0,
                ),
            )
            community_spouse_eligible = where(
                (state == states.IL) & (assistance_unit_size == 1),
                community_spouse_eligible
                | (np.round(il_res_ex_cs, 6) <= np.round(il_rem_exp_r, 6)),
                community_spouse_eligible,
            )
        nh_special_disregard_spousal = (
            (state == states.NH)
            & has_community_spouse
            & (assistance_unit_size == 1)
            & (pathway == pathways.SPECIAL_INCOME)
        )
        community_spouse_eligible = where(
            nh_special_disregard_spousal,
            no_community_spouse_eligible,
            community_spouse_eligible,
        )
        if np.any((state == states.VT) & (assistance_unit_size == 2)):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                compute_vt_couple_budgets64,
            )

            _vt_res_dec = compute_vt_couple_budgets64(person, period, parameters)
            _vt_cpl_mask = (state == states.VT) & (assistance_unit_size == 2)
            _vt_use_ind_r = _vt_cpl_mask & _vt_res_dec["vt_choose_ind"]
            _vt_ind_ok = np.round(_vt_res_dec["vt_own_res64"], 6) <= np.round(
                float(p.vt.resources.individual), 6
            )
            _vt_cpl_ok = np.round(_vt_res_dec["vt_joint_res64"], 6) <= np.round(
                float(p.vt.resources.couple), 6
            )
            no_community_spouse_eligible = where(
                _vt_cpl_mask,
                where(_vt_use_ind_r, _vt_ind_ok, _vt_cpl_ok),
                no_community_spouse_eligible,
            )
        if np.any((state == states.HI) & (assistance_unit_size == 2)):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                compute_hi_ltss_net_and_ocn64,
            )

            _hi_res_dec = compute_hi_ltss_net_and_ocn64(person, period, parameters)
            _hi_cpl_mask = (state == states.HI) & (assistance_unit_size == 2)
            _hi_use_sep_r = _hi_cpl_mask & _hi_res_dec["hi_use_sep"]
            _hi_ind_ok = np.round(_hi_res_dec["hi_own_res64"], 6) <= np.round(
                float(p.hi.resources.individual), 6
            )
            _hi_cpl_ok = np.round(_hi_res_dec["hi_joint_res64"], 6) <= np.round(
                float(p.hi.resources.couple), 6
            )
            no_community_spouse_eligible = where(
                _hi_cpl_mask,
                where(_hi_use_sep_r, _hi_ind_ok, _hi_cpl_ok),
                no_community_spouse_eligible,
            )
        # NY temporary-stay couple resource budget (GIS 26 MA/05 Att. 1 p. 2:
        # $44,796 in 2026) and incurred-bill resource offset on non-community-
        # spouse budgets (18 NYCRR § 360-4.8; 03 OMM/ADM-1 p. 10; 91 ADM-17 p. 9).
        from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
            _row_explicit_input_in_sim,
        )

        ny_dc_row_direct = _cr_row_direct | has_res_cents
        _ind_cr_row_ny = _row_explicit_input_in_sim(
            person,
            period,
            "medicaid_ltss_individual_countable_resources",
            branch_name=res_b,
        )
        ny_dc_mu_has_ind = np.asarray(
            person.marital_unit.any(_ind_cr_row_ny | (ind_res64 > 0.0)), dtype=bool
        )
        ny_dc_mu_has_agg = np.asarray(
            person.marital_unit.any(ny_dc_row_direct), dtype=bool
        )
        ny_dc_mu_max_agg64 = np.asarray(
            person.marital_unit.max(where(ny_dc_row_direct, resources64, 0.0)),
            dtype=np.float64,
        )
        ny_dc_ind_res64 = where(
            ny_dc_mu_has_ind,
            ind_res64,
            where(ny_dc_mu_has_agg, ny_dc_mu_max_agg64, ind_res64),
        )
        ny_dc_couple_res64 = where(
            person.marital_unit.nb_persons() == 2,
            where(
                ny_dc_mu_has_ind,
                person.marital_unit.sum(ind_res64),
                where(
                    ny_dc_mu_has_agg,
                    ny_dc_mu_max_agg64,
                    person.marital_unit.sum(ind_res64),
                ),
            ),
            where(ny_dc_row_direct, resources64, ind_res64),
        )
        ny_is_entry_temp_res = (state == states.NY) & np.asarray(
            person("ny_medicaid_ltss_is_entry_or_temporary_stay", period), dtype=bool
        )
        ny_couple_res = (
            ny_is_entry_temp_res & (assistance_unit_size == 2) & (~has_community_spouse)
        )
        ny_couple_res64 = ny_dc_couple_res64
        ny_couple_bills64 = where(
            person.marital_unit.nb_persons() == 2,
            person.marital_unit.sum(ny_unpaid_bills64),
            ny_unpaid_bills64,
        )
        no_community_spouse_eligible = where(
            ny_couple_res,
            np.round(np.maximum(ny_couple_res64 - ny_couple_bills64, 0.0), 6)
            <= np.round(float(p.ny.resources.couple), 6),
            where(
                (state == states.NY) & (ny_unpaid_bills64 > 0.0),
                np.round(np.maximum(resources64 - ny_unpaid_bills64, 0.0), 6)
                <= np.round(resource_limit64, 6),
                no_community_spouse_eligible,
            ),
        )
        # DC couple budget (assistance_unit_size == 2, no community spouse;
        # CMS-approved SPA DC-22-0014 p. 10): honor the SAME single coherent
        # couple-level election (combined vs separate) chosen across income and
        # resources in is_medicaid_ltss_income_eligible — never mixing combined
        # resources with separate income or vice versa.
        dc_couple_res = (
            (state == states.DC) & (assistance_unit_size == 2) & (~has_community_spouse)
        )
        dc_couple_res64 = ny_dc_couple_res64
        dc_comb_res_ok_gate = np.round(dc_couple_res64, 6) <= np.round(
            float(p.dc.resources.couple), 6
        )
        dc_sep_res_ok_gate = np.round(ny_dc_ind_res64, 6) <= np.round(
            float(p.dc.resources.individual), 6
        )
        if np.any(dc_couple_res):
            dc_mu_2_res = dc_couple_res & (person.marital_unit.nb_persons() == 2)
            dc_res_chosen = dc_comb_res_ok_gate | dc_sep_res_ok_gate
            if np.any(dc_mu_2_res):
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                    compute_dc_same_room_couple_election,
                )

                _, _dc_elect_arr, _ = compute_dc_same_room_couple_election(
                    person, period, parameters
                )
                if _dc_elect_arr is not None and len(_dc_elect_arr) == person.count:
                    dc_res_chosen = where(
                        dc_mu_2_res,
                        where(_dc_elect_arr, dc_comb_res_ok_gate, dc_sep_res_ok_gate),
                        dc_res_chosen,
                    )
            no_community_spouse_eligible = where(
                dc_couple_res,
                dc_res_chosen,
                no_community_spouse_eligible,
            )
        # DC 29 DCMR § 9802.2 & 42 U.S.C. § 1382h(b) (§ 1619(b)): SSI
        # recipients (including deemed § 1619(b) status) are categorically
        # exempt from the DC LTSS resource test.
        from policyengine_us.tools.ltss_mn_inputs import receives_ssi_for_period

        dc_ssi_res_exempt = (state == states.DC) & (
            (person("medicaid_ltss_ssi_income", period) > 0)
            | receives_ssi_for_period(person, period, branch_name=res_b)
            | np.asarray(
                person("medicaid_ltss_has_section_1619b_ssi_status", period), dtype=bool
            )
        )
        # California DHCS ACWDL 25-14 (p. 2): pre-January 1, 2026 Medi-Cal
        # beneficiaries remain exempt from the reinstated $130,000 asset test
        # until their first post-2025 annual renewal or qualifying change-in-
        # circumstance review.
        ca_pre2026_awaiting_renewal = (
            (state == states.CA)
            & (period.start.year >= 2026)
            & np.asarray(
                person("ca_medicaid_ltss_pre_2026_enrollee_awaiting_renewal", period),
                dtype=bool,
            )
        )
        modeled_pathway = pathway != pathways.UNMODELED

        res_elig = modeled_pathway & (
            va_non_abd_under_18
            | dc_ssi_res_exempt
            | ca_pre2026_awaiting_renewal
            | where(
                has_community_spouse,
                community_spouse_eligible,
                no_community_spouse_eligible,
            )
        )
        if np.any(state == states.MO):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                mo_child_has_active_cec,
            )

            res_elig = res_elig | (
                modeled_pathway & mo_child_has_active_cec(person, period, parameters)
            )
        return res_elig
