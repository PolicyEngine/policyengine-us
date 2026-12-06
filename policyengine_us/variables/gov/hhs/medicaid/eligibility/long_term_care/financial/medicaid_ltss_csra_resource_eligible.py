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
        "67:46:05:30 $2,000 individual limit; 67:46:07:08 annual "
        "redetermination transfer window), Alaska (7 AAC 40.270(a)(1) "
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
        "incapacity), and New Mexico (42 USC 1396r-5(c)(3)), setting "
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
                (state == states.UT) & (assistance_unit_size == 2),
                (state == states.MT) & (assistance_unit_size == 1),
                (state == states.MT) & (assistance_unit_size == 2),
                (state == states.ND) & (assistance_unit_size == 1),
                (state == states.ND) & (assistance_unit_size == 2),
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
                        person("medicaid_ltss_setting", period)
                        == person(
                            "medicaid_ltss_setting", period
                        ).possible_values.INSTITUTIONAL
                    )
                    == 2
                ),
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
                p.ut.resources.couple,
                p.mt.resources.individual,
                p.mt.resources.couple,
                p.nd.resources.individual,
                p.nd.resources.couple,
                p.ma.resources.individual,
                p.ma.resources.couple,
                p.mn.resources.individual,
                p.mn.resources.couple,
                p.mo.resources.individual,
                p.mo.resources.couple,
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

        resources_cents = person("medicaid_ltss_countable_resources_cents", period)
        has_resources_cents = resources_cents >= 0
        resources_f32_top = np.asarray(resources, dtype=np.float32)
        res_sim = getattr(person, "simulation", None)
        res_branch = getattr(res_sim, "branch_name", "default")
        agg_res_holder = (
            person.get_holder("medicaid_ltss_countable_resources")
            if res_sim is not None
            else None
        )
        agg_res_direct = (
            agg_res_holder is not None
            and period in agg_res_holder.get_input_periods(branch_name=res_branch)
        )
        resources_res_direct = np.asarray(
            person("medicaid_ltss_countable_resources_precision_residual", period),
            dtype=np.float32,
        )
        ind_resources_f32 = np.asarray(
            person("medicaid_ltss_individual_countable_resources", period),
            dtype=np.float32,
        )
        ind_resources_res = np.asarray(
            person(
                "medicaid_ltss_individual_countable_resources_precision_residual",
                period,
            ),
            dtype=np.float32,
        )

        def _is_res_var_reformed(v_name):
            _r_sim = getattr(person, "simulation", None)
            if _r_sim is None:
                return False
            from policyengine_us.system import system as _csra_base_sys

            _rv = _r_sim.tax_benefit_system.variables.get(v_name)
            _bv = _csra_base_sys.variables.get(v_name)
            if _rv is None or _bv is None:
                return True
            _rfn = _rv.get_formula(period)
            _bfn = _bv.get_formula(period)
            return (
                getattr(_rv, "is_neutralized", False)
                or getattr(_rv, "is_deleted", False)
                or getattr(_rv, "adds", None) != getattr(_bv, "adds", None)
                or getattr(_rv, "subtracts", None) != getattr(_bv, "subtracts", None)
                or getattr(_rv, "defined_for", None)
                != getattr(_bv, "defined_for", None)
                or getattr(_rv, "default_value", None)
                != getattr(_bv, "default_value", None)
                or getattr(_rv, "end", None) != getattr(_bv, "end", None)
                or getattr(_rv, "uprating", None) != getattr(_bv, "uprating", None)
                or (
                    _rfn is not _bfn
                    and (
                        _rfn is None
                        or _bfn is None
                        or getattr(_rfn, "__code__", None)
                        != getattr(_bfn, "__code__", None)
                    )
                )
            )

        is_couple_au = person("medicaid_ltss_assistance_unit_size", period) == 2
        ind_res_reformed = _is_res_var_reformed(
            "medicaid_ltss_individual_countable_resources"
        )
        ind_res_max_ulp = (
            float(np.spacing(np.max(np.abs(ind_resources_f32))))
            if ind_resources_f32.size
            else 0.0
        )
        ind_res_lim = np.maximum(
            512.0 * np.spacing(np.abs(ind_resources_f32)).astype(np.float64),
            8.0 * ind_res_max_ulp,
        )
        ind_res_valid = (
            (not ind_res_reformed)
            & (ind_resources_res != 0.0)
            & (np.abs(ind_resources_res.astype(np.float64)) <= ind_res_lim)
        )
        ind_res64 = where(
            ind_res_valid,
            ind_resources_f32.astype(np.float64) + ind_resources_res.astype(np.float64),
            _recover_cents(ind_resources_f32),
        )
        couple_ind_sum64 = person.marital_unit.sum(ind_res64)
        couple_ind_sum_f32 = person.marital_unit.sum(ind_resources_f32)
        dir_res_max_ulp = (
            float(np.spacing(np.max(np.abs(resources_f32_top))))
            if resources_f32_top.size
            else 0.0
        )
        dir_res_lim = np.maximum(
            512.0 * np.spacing(np.abs(resources_f32_top)).astype(np.float64),
            8.0 * dir_res_max_ulp,
        )
        direct_res_valid = (resources_res_direct != 0.0) & (
            np.abs(resources_res_direct.astype(np.float64)) <= dir_res_lim
        )
        agg_res_reformed = _is_res_var_reformed("medicaid_ltss_countable_resources")
        use_couple_exact_sum = (
            (not agg_res_direct)
            & (not agg_res_reformed)
            & is_couple_au
            & (resources_f32_top == np.asarray(couple_ind_sum_f32, dtype=np.float32))
        )
        use_ind_res = (
            (not agg_res_direct)
            & (not agg_res_reformed)
            & ~is_couple_au
            & ind_res_valid
            & (resources_f32_top == ind_resources_f32)
        )
        has_resources_res = (
            (agg_res_direct & direct_res_valid) | use_couple_exact_sum | use_ind_res
        )
        resources64 = where(
            has_resources_cents,
            resources_cents.astype(np.float64) / 100.0,
            where(
                agg_res_direct & direct_res_valid,
                resources_f32_top.astype(np.float64)
                + resources_res_direct.astype(np.float64),
                where(
                    use_couple_exact_sum,
                    couple_ind_sum64,
                    where(
                        use_ind_res,
                        ind_res64,
                        _recover_cents(resources),
                    ),
                ),
            ),
        )
        resource_limit64 = _recover_cents(resource_limit)
        no_community_spouse_eligible = np.round(resources64, 6) <= np.round(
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
        csra_f32 = np.asarray(csra, dtype=np.float32)
        csra_res = np.asarray(
            person("medicaid_ltss_csra_precision_residual", period), dtype=np.float32
        )
        branch_name = getattr(person.simulation, "branch_name", "default")
        csra_holder = (
            person.get_holder("medicaid_ltss_csra")
            if getattr(person, "simulation", None) is not None
            else None
        )
        direct_csra_override = (
            csra_holder is not None
            and period in csra_holder.get_input_periods(branch_name=branch_name)
        )
        csra_ov_explicit = np.asarray(
            person("medicaid_ltss_csra_override", period) >= 0, dtype=bool
        )
        csra_row_explicit = (
            np.full(person.count, direct_csra_override, dtype=bool) | csra_ov_explicit
        )
        if direct_csra_override and getattr(person, "simulation", None) is not None:
            _csra_mk_h = (
                person.get_holder("medicaid_ltss_csra_explicit_marker")
                if "medicaid_ltss_csra_explicit_marker"
                in person.simulation.tax_benefit_system.variables
                else None
            )
            if _csra_mk_h is not None and period in _csra_mk_h.get_input_periods(
                branch_name=branch_name
            ):
                csra_row_explicit = np.asarray(
                    person("medicaid_ltss_csra_explicit_marker", period), dtype=bool
                )
                if not np.all(csra_row_explicit):
                    _csra_v = person.simulation.tax_benefit_system.variables.get(
                        "medicaid_ltss_csra"
                    )
                    _csra_fn = (
                        _csra_v.get_formula(period) if _csra_v is not None else None
                    )
                    if _csra_fn is not None:
                        _csra_calc = _csra_fn(person, period, parameters)
                        csra = where(csra_row_explicit, csra, _csra_calc)
                        csra64 = where(
                            csra_row_explicit,
                            csra64,
                            _recover_cents_legacy(_csra_calc),
                        )
        csra_reformed = False
        csra_abolished = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            v_obj = person.simulation.tax_benefit_system.variables.get(
                "medicaid_ltss_csra"
            )
            b_obj = _baseline_system.variables.get("medicaid_ltss_csra")
            if v_obj is None or b_obj is None:
                csra_reformed = True
            else:
                v_fn = v_obj.get_formula(period)
                b_fn = b_obj.get_formula(period)
                v_end = getattr(v_obj, "end", None)
                b_end = getattr(b_obj, "end", None)
                end_changed = v_end != b_end and (
                    v_end is not None and str(v_end) < str(period.start)
                ) != (b_end is not None and str(b_end) < str(period.start))
                try:
                    ab = parameters(period).gov.abolitions
                    csra_abolished = "medicaid_ltss_csra" in ab and bool(
                        ab["medicaid_ltss_csra"]
                    )
                except Exception:
                    pass
                csra_reformed = (
                    getattr(v_obj, "is_neutralized", False)
                    or getattr(v_obj, "is_deleted", False)
                    or csra_abolished
                    or end_changed
                    or getattr(v_obj, "defined_for", None)
                    != getattr(b_obj, "defined_for", None)
                    or getattr(v_obj, "default_value", None)
                    != getattr(b_obj, "default_value", None)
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
        # Use float64 residual when directly supplied above $131,072 so pathway
        # routing and the CSRA resource gate agree on exact cents, while
        # rejecting stale residuals when CSRA is abolished or reformed away.
        csra_res_valid = (
            (not csra_abolished)
            & (csra_res != 0.0)
            & (
                np.abs(csra_res.astype(np.float64))
                <= 16.0 * np.spacing(np.abs(csra_f32)).astype(np.float64)
            )
        )
        csra64 = (
            np.zeros_like(csra_f32, dtype=np.float64)
            if csra_abolished
            else np.where(
                csra_res_valid,
                csra_f32.astype(np.float64) + csra_res.astype(np.float64),
                _recover_cents_legacy(csra),
            )
        )
        # Preserve exact float64 50% CSRA precision when an exact-cent
        # first-institutionalization snapshot override is supplied (above
        # PolicyEngine Core's $131,072 float32 ceiling, e.g., $300,000.10
        # snapshot -> exact $150,000.05 CSRA), unless CSRA is directly supplied.
        first_snapshot_cents = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
            period,
        )
        first_snapshot_raw = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
            period,
        )
        first_snapshot_res = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual",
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
        # Federal 42 U.S.C. § 1396r-5(c)(1)(A) sets the MCCA spousal-impoverishment
        # cutoff at continuous stays beginning on or after September 30, 1989 (governing
        # over Montana ARM 37.82.1331(1)'s October 1, 1989 phrasing).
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
            & ~csra_row_explicit
            & (not csra_reformed)
        )
        csra64 = where(
            exact_snapshot_active,
            exact_snapshot_csra64,
            csra64,
        )
        tn_declined_csrma64 = where(
            state == states.TN,
            np.minimum(
                np.maximum(
                    _recover_unique_cent(
                        person("tn_medicaid_ltss_declined_csrma", period)
                    ),
                    0.0,
                ),
                csra64,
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
            np.maximum(csra64 - tn_declined_csrma64, 0.0) + ak_additional_csra64
        )
        spouse_resources = person(
            "medicaid_ltss_community_spouse_countable_resources",
            period,
        )
        spouse_resources_cents = person(
            "medicaid_ltss_community_spouse_countable_resources_cents",
            period,
        )
        has_spouse_cents = spouse_resources_cents >= 0
        resources_f32 = np.asarray(resources, dtype=np.float32)
        spouse_resources_f32 = np.asarray(spouse_resources, dtype=np.float32)
        from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
            _row_explicit_input_in_sim,
        )

        sp_direct_row = _row_explicit_input_in_sim(
            person,
            period,
            "medicaid_ltss_community_spouse_countable_resources",
            branch_name=res_branch,
        )
        spouse_res_direct = np.asarray(
            person(
                "medicaid_ltss_community_spouse_countable_resources_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        ext_spouse_res = np.asarray(
            person(
                "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        represented_spouse_mu = person.marital_unit.nb_persons() == 2
        sp_res_reformed = _is_res_var_reformed(
            "medicaid_ltss_community_spouse_countable_resources"
        )
        mu_spouse_res = np.asarray(
            person.marital_unit.sum(ind_resources_res) - ind_resources_res,
            dtype=np.float32,
        )
        if not sp_res_reformed:
            ext_spouse_val_f32 = np.asarray(
                max_(
                    person(
                        "medicaid_ltss_non_delaware_community_spouse_countable_resources",
                        period,
                    ),
                    0,
                ),
                dtype=np.float32,
            )
            ind_cr_base_f32 = np.asarray(
                max_(person("medicaid_ltss_individual_countable_resources", period), 0),
                dtype=np.float32,
            )
            mu_spouse_val_f32 = np.asarray(
                person.marital_unit.sum(ind_cr_base_f32) - ind_cr_base_f32,
                dtype=np.float32,
            )
            spouse_resources_f32 = np.where(
                sp_direct_row,
                spouse_resources_f32,
                np.where(
                    represented_spouse_mu,
                    mu_spouse_val_f32,
                    ext_spouse_val_f32,
                ),
            )
            spouse_resources = spouse_resources_f32
        if sp_res_reformed:
            spouse_res_raw = np.where(
                sp_direct_row,
                spouse_res_direct,
                np.zeros_like(spouse_res_direct, dtype=np.float32),
            )
        else:
            spouse_res_raw = np.where(
                sp_direct_row,
                spouse_res_direct,
                np.where(
                    represented_spouse_mu,
                    np.zeros_like(mu_spouse_res, dtype=np.float32)
                    if ind_res_reformed
                    else mu_spouse_res,
                    ext_spouse_res,
                ),
            )
        sp_max_ulp = (
            float(np.spacing(np.max(np.abs(spouse_resources_f32))))
            if spouse_resources_f32.size
            else 0.0
        )
        sp_res_lim = np.maximum(
            512.0 * np.spacing(np.abs(spouse_resources_f32)).astype(np.float64),
            8.0 * sp_max_ulp,
        )
        has_spouse_res = (spouse_res_raw != 0.0) & (
            np.abs(spouse_res_raw.astype(np.float64)) <= sp_res_lim
        )
        spouse_resources64 = where(
            has_spouse_cents,
            spouse_resources_cents.astype(np.float64) / 100.0,
            where(
                has_spouse_res,
                spouse_resources_f32.astype(np.float64)
                + spouse_res_raw.astype(np.float64),
                _recover_cents(spouse_resources),
            ),
        )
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
        both_exact_init = (
            has_resources_cents | has_resources_res | res_unique_cent
        ) & (has_spouse_cents | has_spouse_res | sp_unique_cent)
        any_init_cents = (
            has_resources_cents | has_resources_res | has_spouse_cents | has_spouse_res
        )
        current_couple_resources = where(
            both_exact_init,
            resources64 + spouse_resources64,
            where(
                any_init_cents,
                np.round(
                    where(
                        has_resources_cents | has_resources_res,
                        resources64,
                        resources_f32.astype(np.float64),
                    )
                    + where(
                        has_spouse_cents | has_spouse_res,
                        spouse_resources64,
                        spouse_resources_f32.astype(np.float64),
                    ),
                    2,
                ),
                (resources_f32 + spouse_resources_f32).astype(np.float64),
            ),
        )
        has_community_spouse = person("medicaid_ltss_has_community_spouse", period)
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
            & (not direct_csra_override)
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
                    _recover_cents(p.federal.csra.maximum),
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
        awaiting_f32_raw = np.asarray(raw_awaiting_transfer, dtype=np.float32)
        awaiting_res_raw = np.asarray(
            person(
                "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        has_awaiting_res = (awaiting_res_raw != 0.0) & (
            np.abs(awaiting_res_raw.astype(np.float64))
            <= 16.0 * np.spacing(np.abs(awaiting_f32_raw)).astype(np.float64)
        )
        awaiting_transfer_cents = person(
            "medicaid_ltss_csra_resources_awaiting_transfer_cents", period
        )
        has_awaiting_cents = awaiting_transfer_cents >= 0
        awaiting_transfer_raw64 = where(
            has_awaiting_cents,
            awaiting_transfer_cents.astype(np.float64) / 100.0,
            where(
                has_awaiting_res,
                awaiting_f32_raw.astype(np.float64)
                + awaiting_res_raw.astype(np.float64),
                _recover_cents(raw_awaiting_transfer),
            ),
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
        # unless exact-cent integer overrides are supplied.
        # Preserve Batch 4's exact legacy float32/float64 behavior when neither
        # operand uses an exact-cent integer override, and use exact float64
        # cents (preserving exact transfer_cap64) whenever either override is
        # supplied.
        legacy_csra64 = _recover_cents_legacy(csra)
        legacy_tn_declined64 = where(
            state == states.TN,
            np.minimum(
                np.maximum(
                    _recover_unique_cent(
                        person("tn_medicaid_ltss_declined_csrma", period)
                    ),
                    0.0,
                ),
                legacy_csra64,
            ),
            0.0,
        )
        legacy_effective_csra64 = (
            np.maximum(legacy_csra64 - legacy_tn_declined64, 0.0) + ak_additional_csra64
        )
        legacy_transfer_cap64 = where(
            state == states.CO,
            where(
                co_prior_award >= 0,
                _recover_cents_legacy(co_prior_award),
                _recover_cents_legacy(p.federal.csra.maximum),
            ),
            legacy_effective_csra64,
        )
        legacy_awaiting_transfer = where(
            transfer_window_state,
            np.minimum(
                np.maximum(_recover_cents_legacy(raw_awaiting_transfer), 0.0),
                legacy_transfer_cap64,
            ),
            0.0,
        )
        resources_f32 = np.asarray(resources, dtype=np.float32)
        awaiting_f32 = where(
            transfer_window_state,
            np.minimum(
                np.maximum(np.asarray(raw_awaiting_transfer, dtype=np.float32), 0.0),
                np.asarray(legacy_transfer_cap64, dtype=np.float32),
            ),
            np.float32(0.0),
        )
        legacy_both_cent_injective = (
            0.5 * np.spacing(np.abs(resources_f32)).astype(np.float64) < 0.005
        ) & (0.5 * np.spacing(np.abs(awaiting_f32)).astype(np.float64) < 0.005)
        legacy_continuing = np.maximum(
            where(
                legacy_both_cent_injective,
                _recover_cents_legacy(resources) - legacy_awaiting_transfer,
                resources_f32.astype(np.float64) - awaiting_f32.astype(np.float64),
            ),
            0.0,
        )
        # Only let an exact-cent snapshot override switch continuing arithmetic
        # out of legacy float32 cancellation when the exact snapshot cap is
        # actually active and binding on the awaiting-transfer amount.
        snapshot_caps_awaiting = exact_snapshot_active & (
            awaiting_transfer_raw64 > transfer_cap64
        )
        any_continuing_cents = (
            has_resources_cents
            | has_awaiting_cents
            | snapshot_caps_awaiting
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
        continuing_applicant_resources = where(
            any_continuing_cents,
            np.maximum(resources64 - awaiting_transfer, 0.0),
            legacy_continuing,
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
        refusal_tested_resources = where(
            (state == states.OH) & (oh_solely_owned >= 0),
            _recover_cents(oh_solely_owned),
            resources64,
        )
        # Under 42 USC 1396r-5(c)(2)(B), only combined resources exceeding the
        # statutory CSRA computed under § (f)(2)(A) are attributable to the
        # institutionalized spouse at initial eligibility (see conflict
        # us-tn:medicaid-ltss-declined-csrma-initial-attribution); a declined
        # CSRMA only reduces the continuing transfer-window cap (transfer_cap64).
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
        ny_coc_res64 = np.where(
            (state == states.NY) & (~ny_is_hosp_res),
            _recover_cents(max_(person("medicaid_ltss_cost_of_care", period), 0)),
            0.0,
        )
        ny_mn_exp_res64 = where(
            state == states.NY,
            _recover_cents(
                max_(person("medicaid_ltss_medically_needy_expenses", period), 0)
            ),
            0.0,
        )
        ny_unpaid_bills64 = ny_coc_res64 + ny_mn_exp_res64
        ordinary_initial_eligible = np.round(
            np.maximum(current_couple_resources - ny_unpaid_bills64, 0.0), 6
        ) <= np.round(csra64 + ak_additional_csra64 + resource_limit64, 6)
        # Michigan BEM 402 pp. 2, 4-5: existing SSI-related Medicaid recipients
        # whose prior asset group included the community spouse (or whose
        # community spouse receives SSI-related MA/SSI) skip IAA/CSRA at
        # initial eligibility and begin the 12-month presumed asset eligible
        # period. During the 12-month presumed period, continuing eligibility
        # passes without retesting current assets; once the presumed period
        # ends, BEM 402 p. 5 tests only the applicant's own countable assets
        # under BEM 400 ($9,950 limit in 2026) with no post-period transfer disregard.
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
            | csra_row_explicit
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
            | (
                spousal_refusal_exception
                & (
                    np.round(
                        np.maximum(refusal_tested_resources - ny_unpaid_bills64, 0.0), 6
                    )
                    <= np.round(resource_limit64, 6)
                )
            )
            | mi_existing_ssi_exc
            | ca_hardship_exc
        )
        community_spouse_eligible = (assistance_unit_size == 1) & where(
            is_initial_determination,
            initial_community_spouse_eligible,
            mi_in_presumed_period
            | ca_hardship_exc
            | (
                (~ca_missing_cont_snap)
                & (
                    np.round(
                        np.maximum(
                            continuing_applicant_resources - ny_unpaid_bills64, 0.0
                        ),
                        6,
                    )
                    <= np.round(resource_limit64, 6)
                )
            ),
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
        # CMS-approved SPA NH-24-0006 § C (p. 53): on the New Hampshire
        # 300% special-income institutional category, disregard all separately
        # owned community-spouse resources and test only the applicant's own
        # countable resources against the $7,500 effective individual limit.
        # Gate strictly on pathway == SPECIAL_INCOME so direct countable_income
        # overrides routing to INSTITUTIONAL_MEDICALLY_NEEDY never disregard
        # spousal assets.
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
        # ARSD 67:46:05:42(4), OK/KY/AR pre-1989 rules & 42 USC 1396r-5
        # effective-date note: continuous stays beginning before September 30,
        # 1989 test only the applicant's own countable resources against the
        # individual limit. Apply NY's 18 NYCRR § 360-4.8(b) qualifying medical
        # bill offset to individual resources BEFORE the pre-MCCA gate so pre-
        # MCCA applicants with a community spouse receive the bill offset.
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
        # (mo_medicaid_ltss_spouses_share_same_room), preserve the more
        # advantageous individual resource budget ($6,295.50) alongside the
        # pooled couple budget ($12,591) so a spouse meeting the individual
        # limit is never denied because the couple's combined total exceeds
        # $12,591.
        mo_same_room_cpl_mask = (
            (state == states.MO)
            & (assistance_unit_size == 2)
            & (person.marital_unit.nb_persons() == 2)
            & (~has_community_spouse)
            & person.marital_unit("mo_medicaid_ltss_spouses_share_same_room", period)
            & (
                person.marital_unit.sum(
                    ne_setting_res == ne_setting_res.possible_values.INSTITUTIONAL
                )
                == 2
            )
        )
        mo_ind_res_ok = np.round(ind_res64, 6) <= np.round(
            float(p.mo.resources.individual), 6
        )
        no_community_spouse_eligible = where(
            mo_same_room_cpl_mask,
            no_community_spouse_eligible | mo_ind_res_ok,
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
                proj_m = np.where(is_h_m, 0.0, coc_m)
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
            il_cur_b = compute_il_same_room_budgets64(person, period, parameters)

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
                    ):
                        continue
                    prev_set = person("medicaid_ltss_setting", p_prev)
                    in_prev = active_hist & (
                        prev_set == ne_setting_res.possible_values.INSTITUTIONAL
                    )
                    if not np.any(in_prev):
                        continue
                    prev_rem_exp, prev_is_cpl = _il_month_rem_exp64(p_prev)
                    prev_ind_res = _recover_cents(
                        max_(person("medicaid_ltss_countable_resources", p_prev), 0)
                    )
                    prev_res = np.where(
                        prev_is_cpl,
                        person.marital_unit.sum(
                            _recover_cents(
                                max_(
                                    person(
                                        "medicaid_ltss_individual_countable_resources",
                                        p_prev,
                                    ),
                                    0,
                                )
                            )
                        ),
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
        # Vermont HBEE § 29.04(d)(4): optional group-of-2 couple budget uses
        # symmetric couple resources ($3,000) or reverts to group-of-1 ($2,000)
        # when more advantageous.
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
        # Approved SPA HI-19-0001 p. 12: for a Hawaii same-room couple
        # (assistance_unit_size == 2), apply the MORE ADVANTAGEOUS of joint
        # ($3,000 couple, symmetric across spouses) vs. separate ($2,000 each).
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
        # medicaid_ltss_countable_resources is a whole-unit total per its input
        # contract: when supplied directly on one or both rows of a couple
        # without individual resource inputs, take marital_unit.max (never sum
        # to double-count); when individual countable resources are supplied,
        # sum each spouse's own resources.
        ny_dc_row_direct = _cr_row_direct | has_resources_cents
        _ind_cr_row_ny = _row_explicit_input_in_sim(
            person,
            period,
            "medicaid_ltss_individual_countable_resources",
            branch_name=res_branch,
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
            if np.any(dc_mu_2_res) and res_sim is not None:
                _ = person("is_medicaid_ltss_income_eligible", period)
                _dc_ec_key = (
                    res_branch,
                    str(period),
                    getattr(res_sim, "_inputs_set", 0),
                )
                _dc_ec_map = getattr(res_sim, "_ltss_dc_couple_elect_comb", None)
                _dc_elect_arr = (
                    _dc_ec_map.get(_dc_ec_key) if isinstance(_dc_ec_map, dict) else None
                )
                if _dc_elect_arr is None:
                    # Forked branches may inherit a cached parent array for
                    # is_medicaid_ltss_income_eligible without running its
                    # formula on this branch; evaluate the active formula on
                    # this branch's isolated state so the DC couple election
                    # matches this branch even if the parent later mutates.
                    _inc_var_dc = res_sim.tax_benefit_system.variables.get(
                        "is_medicaid_ltss_income_eligible"
                    )
                    _inc_fn_dc = (
                        _inc_var_dc.get_formula(period)
                        if _inc_var_dc is not None
                        else None
                    )
                    if callable(_inc_fn_dc):
                        _inc_fn_dc(person, period, parameters)
                        _dc_ec_map = getattr(
                            res_sim, "_ltss_dc_couple_elect_comb", None
                        )
                        _dc_elect_arr = (
                            _dc_ec_map.get(_dc_ec_key)
                            if isinstance(_dc_ec_map, dict)
                            else None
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
            | receives_ssi_for_period(person, period, branch_name=res_branch)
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
        return modeled_pathway & (
            dc_ssi_res_exempt
            | ca_pre2026_awaiting_renewal
            | where(
                has_community_spouse,
                community_spouse_eligible,
                no_community_spouse_eligible,
            )
        )
