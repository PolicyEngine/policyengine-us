from policyengine_us.model_api import *


class medicaid_ltss_csra(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS community spouse resource allowance"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    documentation = (
        "Modeled community spouse resource allowance before court or "
        "fair-hearing adjustments. Texas, Delaware, New Jersey, Ohio, "
        "Oregon, Alabama, Indiana, Idaho, Arizona, Tennessee, and New "
        "Mexico apply their floor, half of the first-period snapshot, and "
        "federal cap (42 USC 1396r-5(c)(1)(A) and (f)(2); N.J.A.C. "
        "10:71-4.8(a)1, modeling post-September 30, 1989 "
        "institutionalizations; N.J.A.C. 10:71-4.8(a) excludes stays begun "
        "before September 30, 1989, which return zero when flagged via "
        "nj_medicaid_ltss_pre_october_1989_institutionalization; Ohio Admin. "
        "Code 5160:1-6-04(E)(4)(a)(i)-(ii); OAR 461-160-0580(2); Ala. Admin. Code r. "
        "560-X-25-.16(2)(h) and (9); 405 IAC 2-3-14, 2-3-17, and 2-3-26; IDAPA "
        "16.03.05.736 and .742-.743, following the exact federal bounds in "
        "Idaho's approved State Plan SPAs ID-20-0001 and ID-21-0010; "
        "A.A.C. R9-28-410(B)(1); Tenn. Comp. R. & Regs. "
        "1200-13-20-.08(5)(n)1-2 (formerly (m)1-2); N.M. Admin. Code "
        "§§ 8.281.500.15(B) and 8.200.510.11(LL), following federal "
        "42 USC 1396r-5(f)(2)(A) and (g) service-year bounds rather than "
        "onset-year frozen caps, see us-nm:medicaid-ltss-onset-year-csra-cap). "
        "Under 42 USC 1396r-5(e)(2)(C) and "
        "(f)(2)(A) and Oregon's State Plan, upward annuity-based CSRA "
        "revisions for a community-spouse income shortfall remain post-"
        "initial fair-hearing or court adjustments and are unmodeled. "
        "Florida (Fla. Admin. Code Ann. R. 65A-1.712(4)(c) and "
        "65A-1.716(5)(c)1) and Georgia (GA DHS Medicaid Policy Manual "
        "§ 2502 and Appendix A1) allocate the flat federal maximum "
        "regardless of snapshot. Colorado establishes the CSRA at initial "
        "eligibility from application-date countable resources up to the "
        "federal maximum (10 CCR 2505-10 § 8.100.7.L and M.1.a); continuing "
        "months return any explicit prior intake award "
        "(co_medicaid_ltss_prior_csra_award) without recalculating from "
        "later community-spouse balances or inflating a prior award with "
        "a later year's federal maximum (returning zero when unspecified). "
        "Washington selects its statutory branch from the "
        "actual year and month in which the most recent continuous "
        "institutionalization began: before October 1989 there is no CSRA "
        "allocation; October 1989 through July 2003 uses the federal "
        "maximum; August 2003 onward uses Washington's floor, half of the "
        "beginning-month snapshot, and federal cap. The historical pre-1989 "
        "resource counting rule is implemented separately in the resource "
        "eligibility screen. The allowance is informational during "
        "continuing eligibility, except where it bounds applicant-held "
        "resources awaiting transfer during an active state transfer window."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_2",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=69",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1355",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
        "https://www.nj.gov/humanservices/dmahs/documents/providers-stakeholders/resources/medicaid/2026/26-01_Medicaid_Only_Income_and_Resources_Standards.pdf",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-712",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=329896",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a1/2026-abd-limits/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-14",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-26",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=54",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ID/ID-20-0001.pdf#page=4",
        "https://www.medicaid.gov/Medicaid/spa/downloads/ID-21-0010.pdf#page=4",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.srca.nm.gov/nmac-home/new-mexico-register/volume-xxxvii-issue-16/adopted-rules-issue-16/",
        "https://sdlegislature.gov/Rules/Administrative/67:46:07:02",
        "https://sdlegislature.gov/Rules/Administrative/67:46:07:06",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.506",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=24",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
        "https://www.law.cornell.edu/regulations/kentucky/907-KAR-20-035",
        "https://humanservices.arkansas.gov/rules/medical-services-policy-manual/",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2231-CSRP-1.pdf",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-106",
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-26-SS-003",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        washington = state == states.WA
        florida = state == states.FL
        colorado = state == states.CO
        oregon = state == states.OR
        ohio = state == states.OH
        alabama = state == states.AL
        georgia = state == states.GA
        indiana = state == states.IN
        idaho = state == states.ID
        arizona = state == states.AZ
        tennessee = state == states.TN
        new_mexico = state == states.NM
        south_dakota = state == states.SD
        alaska = state == states.AK
        mississippi = state == states.MS
        oklahoma = state == states.OK
        kentucky = state == states.KY
        arkansas = state == states.AR
        iowa = state == states.IA
        nevada = state == states.NV
        south_carolina = state == states.SC
        wyoming = state == states.WY
        virginia = state == states.VA
        pennsylvania = state == states.PA
        michigan = state == states.MI
        wisconsin = state == states.WI
        rhode_island = state == states.RI
        louisiana = state == states.LA
        west_virginia = state == states.WV
        maryland = state == states.MD
        north_carolina = state == states.NC
        kansas = state == states.KS
        nebraska = state == states.NE
        utah = state == states.UT
        montana = state == states.MT
        north_dakota = state == states.ND
        massachusetts = state == states.MA
        minnesota = state == states.MN
        missouri = state == states.MO
        connecticut = state == states.CT
        illinois = state == states.IL
        maine = state == states.ME
        new_hampshire = state == states.NH
        vermont = state == states.VT
        hawaii = state == states.HI
        california = state == states.CA
        new_york = state == states.NY
        district_of_columbia = state == states.DC
        floor = select(
            [
                (state == states.TX)
                | (state == states.NJ)
                | ohio
                | oregon
                | alabama
                | indiana
                | idaho
                | arizona
                | tennessee
                | new_mexico
                | south_dakota
                | oklahoma
                | kentucky
                | arkansas
                | iowa
                | virginia
                | pennsylvania
                | michigan
                | rhode_island
                | west_virginia
                | maryland
                | north_carolina
                | kansas
                | nebraska
                | utah
                | montana
                | north_dakota
                | missouri
                | new_hampshire
                | district_of_columbia,
                state == states.DE,
                washington,
                south_carolina,
                wisconsin,
                connecticut,
                new_york,
            ],
            [
                p.federal.csra.minimum,
                max_(p.de.csra.state_minimum, p.federal.csra.minimum),
                max_(p.wa.csra.state_minimum, p.federal.csra.minimum),
                max_(p.sc.csra.state_minimum, p.federal.csra.minimum),
                max_(p.wi.csra.minimum, p.federal.csra.minimum),
                max_(p.ct.csra.minimum, p.federal.csra.minimum),
                max_(p.ny.csra.state_minimum, p.federal.csra.minimum),
            ],
            default=0,
        )
        first_snapshot = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
            period,
        )
        first_snapshot_cents = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
            period,
        )
        first_snapshot_res = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual",
            period,
        )
        first_snapshot64 = where(
            first_snapshot_cents >= 0,
            first_snapshot_cents.astype(np.float64) / 100.0,
            np.asarray(first_snapshot, dtype=np.float64)
            + np.asarray(first_snapshot_res, dtype=np.float64),
        )
        # Cal. Welf. & Inst. Code § 14006.2 & ACWDL 90-01 § 50490.5 (p. 102):
        # California computes the CSRA strictly from combined countable
        # nonexempt property at Medi-Cal application when provided; when
        # omitted at initial eligibility, verified application-month combined
        # resources establish the snapshot. A first-institutionalization
        # snapshot never overrides California's application-date rule.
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
        ca_app_snap64 = where(
            ca_app_snap_cents >= 0,
            ca_app_snap_cents.astype(np.float64) / 100.0,
            np.asarray(ca_app_snap, dtype=np.float64)
            + np.asarray(ca_app_snap_res, dtype=np.float64),
        )
        ca_snapshot64 = where(ca_has_app_snap, ca_app_snap64, 0.0)
        snapshot = where(
            washington,
            np.asarray(
                person(
                    "wa_medicaid_ltss_couple_countable_resources_at_most_recent_institutionalization",
                    period,
                ),
                dtype=np.float64,
            ),
            where(california, ca_snapshot64, first_snapshot64),
        )
        modern = np.minimum(
            np.maximum(
                snapshot * float(p.federal.csra.snapshot_share),
                np.asarray(floor, dtype=np.float64),
            ),
            float(p.federal.csra.maximum),
        )
        is_initial = person(
            "medicaid_ltss_is_initial_eligibility_determination", period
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

        own_cents = person("medicaid_ltss_countable_resources_cents", period)
        spouse_cents = person(
            "medicaid_ltss_community_spouse_countable_resources_cents", period
        )
        own_raw = person("medicaid_ltss_countable_resources", period)
        spouse_raw = person(
            "medicaid_ltss_community_spouse_countable_resources", period
        )
        own_resources = where(
            own_cents >= 0,
            own_cents.astype(np.float64) / 100.0,
            _recover_cents(own_raw),
        )
        spouse_resources = where(
            spouse_cents >= 0,
            spouse_cents.astype(np.float64) / 100.0,
            _recover_cents(spouse_raw),
        )
        # Preserve exact float32 sum for Colorado when no integer cents override
        # is supplied (avoiding 1-cent upward drift at e.g. $132,000.01 + $10,000.18).
        any_co_cents = (own_cents >= 0) | (spouse_cents >= 0)
        legacy_couple_resources = np.maximum(
            np.asarray(own_raw, dtype=np.float32)
            + np.asarray(spouse_raw, dtype=np.float32),
            np.float32(0.0),
        ).astype(np.float64)
        current_couple_resources = where(
            any_co_cents,
            np.maximum(own_resources + spouse_resources, 0.0),
            legacy_couple_resources,
        )
        # 10 CCR 2505-10 § 8.100.7.L–M establishes Colorado's CSRA at initial
        # eligibility from application-date combined countable resources (capped
        # at the federal maximum), not from an earlier snapshot. Continuing
        # months preserve only an explicit prior intake award rather than
        # recalculating from later balances or a later year's higher maximum.
        co_prior_award = person("co_medicaid_ltss_prior_csra_award", period)
        colorado_allowance = where(
            is_initial,
            min_(current_couple_resources, p.federal.csra.maximum),
            where(co_prior_award >= 0, co_prior_award, 0),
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
        ia_pre_1989 = iowa & person(
            "ia_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        nv_pre_1989 = nevada & person(
            "nv_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        sc_pre_1989 = south_carolina & person(
            "sc_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wy_pre_1989 = wyoming & person(
            "wy_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        va_pre_1989 = virginia & person(
            "va_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        pa_pre_1989 = pennsylvania & person(
            "pa_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        mi_pre_1989 = michigan & person(
            "mi_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wi_pre_1989 = wisconsin & person(
            "wi_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ri_pre_1989 = rhode_island & person(
            "ri_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        la_pre_1989 = louisiana & person(
            "la_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wv_pre_1989 = west_virginia & person(
            "wv_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        md_pre_1989 = maryland & person(
            "md_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        nc_pre_1989 = north_carolina & person(
            "nc_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ks_pre_1989 = kansas & person(
            "ks_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ne_pre_1989 = nebraska & person(
            "ne_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ut_pre_1989 = utah & person(
            "ut_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        # Candidate: us-mt:medicaid-ltss-pre-mcca-cutoff
        mt_pre_1989 = montana & person(
            "mt_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        nd_pre_1989 = north_dakota & person(
            "nd_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        # Candidate: us-ma:medicaid-ltss-csra-most-recent-vs-first-snapshot
        ma_pre_1989 = massachusetts & person(
            "ma_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        mn_pre_1989 = minnesota & person(
            "mn_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        mo_pre_1989 = missouri & person(
            "mo_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ct_pre_1989 = connecticut & person(
            "ct_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        il_pre_1989 = illinois & person(
            "il_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        me_pre_1989 = maine & person(
            "me_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        nh_pre_1989 = new_hampshire & person(
            "nh_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        vt_pre_1989 = vermont & person(
            "vt_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        hi_pre_1989 = hawaii & person(
            "hi_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ca_pre_1989 = california & person(
            "ca_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ny_pre_1989 = new_york & person(
            "ny_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        dc_pre_1989 = district_of_columbia & person(
            "dc_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        start_year = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_year", period
        )
        start_month = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_month", period
        )
        onset = start_year * 100 + start_month
        # WAC 182-513-1355(2)(a), (3)(a), and (3)(b). Both statutory
        # boundaries are the first day of the month, so year/month suffices.
        nv_prior_award = person("nv_medicaid_ltss_prior_csra_award", period)
        la_prior_award = person("la_medicaid_ltss_prior_csra_award", period)
        il_prior_award = person("il_medicaid_ltss_prior_csra_award", period)
        # Illinois HFS PRN260122A / 89 Ill. Adm. Code § 120.379: continuing
        # cases retain the established intake-year CSRA award (e.g., $135,648
        # established in Dec. 2025) rather than re-indexing to the current
        # year's amount ($143,172 in 2026). Check explicit prior award (raw
        # input without cross-year uprating) first, then any earlier explicitly
        # True initial-determination month (explicit marker == 1) in the sim.
        il_prior_award_exact = np.asarray(il_prior_award, dtype=np.float64)
        il_established_award = np.full(
            person.count, float(p.il.csra.maximum), dtype=np.float64
        )
        if np.any(illinois & ~is_initial):
            sim_il = getattr(person, "simulation", None)
            if sim_il is not None:
                bn_il = getattr(sim_il, "branch_name", "default")
                il_pa_h = person.get_holder("il_medicaid_ltss_prior_csra_award")
                if il_pa_h is not None:
                    pa_ps = sorted(
                        (
                            ip
                            for ip in il_pa_h.get_input_periods(branch_name=bn_il)
                            if ip.start <= period.start
                        ),
                        key=lambda ip: ip.start,
                        reverse=True,
                    )
                    resolved_pa = np.zeros(person.count, dtype=bool)
                    il_pa_raw = np.full(person.count, -1.0, dtype=np.float64)
                    for ip in pa_ps:
                        if np.all(resolved_pa):
                            break
                        arr_pa = il_pa_h.get_array(ip, branch_name=bn_il)
                        if arr_pa is None:
                            continue
                        vals_pa = np.asarray(arr_pa, dtype=np.float64)
                        has_pa = (vals_pa >= 0.0) & ~resolved_pa
                        il_pa_raw = np.where(has_pa, vals_pa, il_pa_raw)
                        resolved_pa = resolved_pa | has_pa
                    il_prior_award_exact = np.where(
                        resolved_pa, il_pa_raw, il_prior_award_exact
                    )
                init_mk_h = person.get_holder(
                    "medicaid_ltss_is_initial_eligibility_determination_explicit_marker"
                )
                init_h = person.get_holder(
                    "medicaid_ltss_is_initial_eligibility_determination"
                )
                if init_h is not None:
                    earlier_init_ps = sorted(
                        (
                            ip
                            for ip in init_h.get_input_periods(branch_name=bn_il)
                            if ip.start < period.start
                        ),
                        key=lambda ip: ip.start,
                        reverse=True,
                    )
                    resolved_il = np.zeros(person.count, dtype=bool)
                    for ip in earlier_init_ps:
                        if np.all(resolved_il):
                            break
                        ip_arr = init_h.get_array(ip, branch_name=bn_il)
                        if ip_arr is None:
                            continue
                        ip_bool = np.asarray(ip_arr, dtype=bool)
                        mk_arr = (
                            init_mk_h.get_array(ip, branch_name=bn_il)
                            if init_mk_h is not None
                            else None
                        )
                        if mk_arr is not None:
                            # Marker == 1 means explicitly supplied in ip; check
                            # ip_bool too so explicit False in June/July never
                            # overwrites an earlier intake-year CSRA.
                            ip_true = (
                                (np.asarray(mk_arr, dtype=np.int32) == 1)
                                & ip_bool
                                & ~resolved_il
                            )
                        else:
                            ip_true = ip_bool & ~resolved_il
                        if np.any(ip_true):
                            try:
                                p_ip = parameters(
                                    ip
                                ).gov.hhs.medicaid.eligibility.long_term_care.financial
                                ip_std = float(p_ip.il.csra.maximum)
                                ip_fed_max = float(p_ip.federal.csra.maximum)
                            except Exception:
                                ip_std = float(p.il.csra.maximum)
                                ip_fed_max = float(p.federal.csra.maximum)
                            ip_val = np.minimum(
                                np.maximum(
                                    snapshot * float(p.federal.csra.snapshot_share),
                                    ip_std,
                                ),
                                ip_fed_max,
                            )
                            il_established_award = np.where(
                                ip_true, ip_val, il_established_award
                            )
                            resolved_il = resolved_il | ip_true
        # 42 U.S.C. § 1396r-5(c), (f) & Approved SPA IL-23-0009 p. 6: Illinois's
        # statutory CSRA standard ($143,172 in 2026) is the state floor; initial
        # CSRA is max(state standard, min(50% onset snapshot, federal maximum)).
        il_initial_csra = np.minimum(
            np.maximum(
                snapshot * float(p.federal.csra.snapshot_share),
                float(p.il.csra.maximum),
            ),
            float(p.federal.csra.maximum),
        )
        il_allowance = where(
            ~is_initial & (il_prior_award_exact >= 0),
            il_prior_award_exact,
            where(~is_initial, il_established_award, il_initial_csra),
        )
        nv_allowance = where(
            ~is_initial & (nv_prior_award >= 0),
            nv_prior_award,
            p.federal.csra.maximum,
        )
        # California (W&I Code § 14006.2; ACWDL 90-01 § 50490.5 p. 102; ACWDL 26-02):
        # 100% of combined countable assets at Medi-Cal application up to the
        # federal maximum. When application-date snapshot is omitted at initial
        # eligibility, verified application-month combined resources establish
        # the snapshot; on continuing determinations without an explicit
        # application snapshot, return 0 rather than falling back to a
        # first-institutionalization snapshot.
        ca_eff_snapshot64 = where(
            ca_has_app_snap,
            ca_app_snap64,
            where(
                is_initial,
                np.maximum(own_resources + spouse_resources, 0.0),
                0.0,
            ),
        )
        ca_allowance = np.minimum(
            np.maximum(ca_eff_snapshot64, 0.0), float(p.federal.csra.maximum)
        )
        allowance = select(
            [
                washington & (onset < p.wa.csra.maximum_regime_start),
                washington & (onset < p.wa.csra.snapshot_regime_start),
                nj_pre_1989
                | sd_pre_1989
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
                # Candidate: us-ma:medicaid-ltss-csra-unindexed-regulation
                # Candidate: us-mn:medicaid-ltss-csra-unindexed-statute
                # Minn. Stat. § 256B.059 subd. 3; 10-144 C.M.R. ch. 332 § 14-4.3;
                # VT HBEE § 29.04; HAR § 17-1725.1-31:
                # flat federal maximum CSRA ($162,660 in 2026)
                florida
                | georgia
                | alaska
                | mississippi
                | wyoming
                | minnesota
                | maine
                | vermont
                | hawaii,
                # Candidate: us-ma:medicaid-ltss-csra-unindexed-regulation
                # Massachusetts (130 CMR 520.016(B)(2)(a) & 42 U.S.C.
                # § 1396r-5(f)(2)(A)(i)): CSRA equals 100% of combined
                # snapshot assets clamped between the federal statutory
                # minimum ($32,532 in 2026) and federal maximum ($162,660).
                massachusetts,
                california,
                illinois,
                louisiana,
                nevada,
                colorado,
            ],
            [
                0,
                p.federal.csra.maximum,
                0,
                p.federal.csra.maximum,
                np.clip(
                    np.maximum(snapshot, 0.0),
                    float(p.federal.csra.minimum),
                    float(p.federal.csra.maximum),
                ),
                ca_allowance,
                il_allowance,
                where(
                    ~is_initial & (la_prior_award >= 0),
                    la_prior_award,
                    p.federal.csra.maximum,
                ),
                nv_allowance,
                colorado_allowance,
            ],
            default=modern,
        )
        has_spouse = person("medicaid_ltss_has_community_spouse", period)
        supported = (
            (state == states.TX)
            | (state == states.DE)
            | washington
            | (state == states.NJ)
            | florida
            | colorado
            | ohio
            | oregon
            | alabama
            | georgia
            | indiana
            | idaho
            | arizona
            | tennessee
            | new_mexico
            | south_dakota
            | alaska
            | mississippi
            | oklahoma
            | kentucky
            | arkansas
            | iowa
            | nevada
            | south_carolina
            | wyoming
            | virginia
            | pennsylvania
            | michigan
            | wisconsin
            | rhode_island
            | louisiana
            | west_virginia
            | maryland
            | north_carolina
            | kansas
            | nebraska
            | utah
            | montana
            | north_dakota
            | massachusetts
            | minnesota
            | missouri
            | connecticut
            | illinois
            | maine
            | new_hampshire
            | vermont
            | hawaii
            | california
            | new_york
            | district_of_columbia
        )
        valid_onset = (
            (start_year >= 1)
            & (start_month >= 1)
            & (start_month <= 12)
            & (onset <= period.start.year * 100 + period.start.month)
        )
        mi_existing_ssi_exc = michigan & person(
            "mi_medicaid_ltss_existing_ssi_related_recipient_exception", period
        )
        computed = where(
            has_spouse & supported & (~washington | valid_onset) & ~mi_existing_ssi_exc,
            allowance,
            0,
        )
        csra_ov = person("medicaid_ltss_csra_override", period)
        return where(csra_ov >= 0, csra_ov, computed)
