from policyengine_us.model_api import *


class MedicaidLTSSFinancialPathway(Enum):
    SPECIAL_INCOME = "Special income"
    INSTITUTIONAL_MEDICALLY_NEEDY = "Institutional medically needy"
    UNMODELED = "Unmodeled"


class medicaid_ltss_financial_pathway(Variable):
    value_type = Enum
    possible_values = MedicaidLTSSFinancialPathway
    default_value = MedicaidLTSSFinancialPathway.UNMODELED
    entity = Person
    label = "Medicaid LTSS financial pathway"
    definition_period = MONTH
    documentation = (
        "Identifies the modeled financial pathway for the opt-in Medicaid "
        "long-term services and supports threshold screen. Except in Ohio, "
        "modeled routes are SSI-related, so a person who is not aged, blind, "
        "or disabled is unmodeled (42 CFR 435.236; 42 CFR 435.1005); Ohio's "
        "special income level pathway covers institutional applicants "
        "regardless of age, blindness, or disability status when excess "
        "income prevents base Medicaid eligibility (Ohio Admin. Code "
        "5160:1-6-03 and 5160:1-6-03.1(B); approved Ohio SPA OH-24-0013, "
        "page 51; this screen does not test base Medicaid eligibility and "
        "routes qualifying Ohio institutional applicants directly through "
        "the special-income threshold). "
        "Institutional pathways are modeled for Texas, Delaware, Washington, "
        "New Jersey, Florida, Colorado, Ohio, Oregon, Alabama, Georgia, "
        "Indiana, and Idaho. New Jersey, Florida, Colorado, Ohio, Oregon, "
        "Alabama, Georgia, Indiana, and Idaho evaluate institutionalized "
        "applicants under individual budgets (assistance unit size 1) "
        "through the 300% special income limit (N.J.A.C. 10:71-5.6(c)5 "
        "Table B Row V; Fla. Admin. Code Ann. R. 65A-1.713(1)(d) and "
        "65A-1.716(5)(b); 10 CCR 2505-10 § 8.100.7.A and 8.100.7.C.2.a; "
        "Ohio Admin. Code 5160:1-6-03.1(B); OAR 461-155-0250(2), "
        "461-135-0745, and 461-135-0750; Ala. Admin. Code r. "
        "560-X-25-.10(1) and .11(2); GA DHS Medicaid Policy Manual §§ 2141 "
        "and 2510; 405 IAC 2-1.1-5(g) and 2-1-1(6); IDAPA 16.03.05.720). "
        "Ohio, Oregon, Alabama, and Indiana cover both "
        "nursing-facility and hospital stays of at least 30 consecutive "
        "days (Ohio Admin. Code 5160:1-6-01.1(A)(4), (20); OAR "
        "461-135-0745; Ala. Admin. Code r. 560-X-25-.11(2); 405 IAC "
        "2-1-1(6)). Georgia's modeled institutional pathway covers "
        "nursing-facility and institutionalized-hospice stays (GA DHS "
        "§§ 2141 and 2510): acute-only Hospital COA (§ 2137) is exempt "
        "from the LTSS home-equity bar under § 2316 and is unmodeled "
        "(hospital inpatient stays fail closed), and Georgia same-facility "
        "or admission-month dual-institutional couples (§§ 2502, 2503, and "
        "2510, where a $3,000 combined couple resource limit applies even "
        "across different facilities during the admission month) fail "
        "closed when flagged via "
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility "
        "(callers must also set that flag for Georgia admission-month "
        "dual-institutional couples in separate facilities). "
        "Idaho restricts the 300% long-term care "
        "pathway to nursing facilities and ICF/IIDs and does not start the "
        "30-day period in a hospital (IDAPA 16.03.05.720 and .735.03), so "
        "hospital inpatient stays fail closed; Idaho's PAARR disability "
        "deeming for skilled-nursing residents (§ 720.05) and 6-month "
        "same-room couple election (§ 720.01) are unmodeled (assistance "
        "unit size 2 fails closed). Arizona qualifying ALTCS institutional "
        "residents under A.R.S. § 36-2934(A)(4), A.A.C. R9-28-406(A)(1) "
        "(NF, age-limited IMD under 21 or 65+, ICF/IID, qualifying "
        "hospice, or qualifying LTC bed in a hospital where "
        "medicaid_ltss_is_hospital_inpatient is false; acute-care-only "
        "hospital stays use the pre-admission setting under AHCCCS EPM "
        "MA521.C and fail closed when medicaid_ltss_is_hospital_inpatient "
        "is true, and refused-HCBS 100%-net living arrangements in "
        "R9-28-406(B) are outside the modeled setting), and CMS § 1115 "
        "expenditure authorities 7(b) and 10 (permitting qualifying "
        "non-ABD under-65 PAS-eligible applicants without requiring "
        "is_ssi_aged_blind_disabled), Tennessee aged, blind, or disabled "
        "Institutional Medicaid residents under Tenn. Comp. R. & Regs. "
        "1200-13-20-.08(5)(c) and (e) (non-ABD child/pregnant hospital "
        "pathways are unmodeled; short-stay hospice and early-death "
        "exceptions are caller-resolved; acute-care Institutional "
        "Medicaid Hospital provides no LTSS so it disallows QITs and is "
        "exempt from the 42 USC 1396p(f) home-equity bar), New Mexico "
        "aged, blind, or disabled Institutional Care Medicaid residents "
        "under N.M. Admin. Code §§ 8.281.400.10, 8.281.500.17, and "
        "8.281.500.18 (nursing facility, ICF/IID, and acute-care hospital "
        ">= 30 days, with acute-care hospital inpatients exempt from the "
        "42 USC 1396p(f)(1)(A) LTSS home-equity bar when "
        "medicaid_ltss_is_hospital_inpatient=True; lower 100% "
        "SSI-FBR route for stays under 30 days is unmodeled, and "
        "entry-month parental income and resource deeming for blind or "
        "disabled minors under age 18 entering an institution from a "
        "parental household under N.M. Admin. Code §§ 8.281.500.16 and "
        ".20 is outside modeled scope—callers must use this screen only "
        "for adults or for minors not subject to entry-month parental "
        "deeming (minors not entering from a parental household, or "
        "minors after the initial month of institutional entry)), South "
        "Dakota aged, blind, or disabled institutional residents (S.D. "
        "Admin. R. 67:46:03:03 and 67:46:04:14: licensed hospital, "
        "nursing facility, or ICF/IID >= 30 consecutive days; assisted "
        "living and adult foster care without HCBS are outside "
        "institutional scope; same-month dual-institutional couples with "
        "a $3,000 combined limit under S.D. Admin. R. 67:46:05:30 and "
        "67:46:05:42(8) fail closed when flagged via "
        "sd_medicaid_ltss_spouses_begin_services_in_same_month), Alaska "
        "aged, blind, or disabled medical-institution residents (Alaska "
        "Stat. § 47.07.020(b)(6); 7 AAC 100.500(2) and 100.502(b): >= 30 "
        "consecutive days requiring SNF/ICF/ICF-IID level of care), and "
        "Mississippi aged, blind, or disabled institutional residents "
        "(23 Miss. Admin. Code Pt. 105, R. 6.3(A)-(B) and R. 7.4: nursing "
        "facility, ICF/IID, or long-term hospitalization >= 30 consecutive "
        "days), Oklahoma aged, blind, or disabled NF/ICF-IID residents "
        "(OAC 317:35-19-21 and 317:35-9-65; acute hospital stays and initial "
        "separation-month minors < 18 under OAC 317:35-9-65 / 317:35-7-36 "
        "fail closed), Kentucky aged, blind, or disabled NF and acute-care "
        "hospital >= 30-day residents (907 KAR 20:005 § 1(3)(c)1; ICF/IID via "
        "ky_medicaid_ltss_is_icf_iid, dual-institutional couples, and "
        "separation-month minors < 18 fail closed), and Arkansas aged, blind, "
        "or disabled NF/ICF-IID residents (AR MS H-111 / E-502; acute "
        "hospital stays and entry-month dual-institutional couples flagged "
        "via ar_medicaid_ltss_is_month_of_institutional_entry fail closed), "
        "Iowa aged, blind, or disabled NF residents aged 21+ (441 IAC "
        "75.6(4)(b) and Iowa Code § 633C.3; under-21, ICF/IID, specialized "
        "NF care, same-room couples, and entry-month dual-institutional "
        "couples fail closed), Nevada aged, blind, or disabled NF/ICF-IID "
        "residents (NV MAM F-110.1 and E-245.2.1; entry-month unmarried "
        "minors through their 18th-birthday attainment month fail closed), "
        "and South Carolina aged, blind, or disabled NF and qualifying "
        "hospital >= 30-day residents (S.C. Code Regs. 126-365(H) and "
        "SC MPPM 304.19; entry-month dual-institutional couples and "
        "entry-month unmarried minors through their 18th-birthday attainment "
        "month under 20 CFR 416.120(c)(4) and SSA POMS SI 01310.115 fail "
        "closed), Wyoming aged, blind, or disabled NF/ICF-IID/hospice/"
        "inpatient hospital residents (Wyo. Rules & Regs. 048.0037.2 § 6(b) / "
        "§ 7; WY EOM M1001D; acute-care hospital and hospice residents cannot "
        "use a Miller Trust), Virginia aged, blind, or disabled NF/ICF-IID "
        "and qualifying acute-hospital inpatient residents and non-ABD "
        "Families and Children institutional applicants "
        "(12VAC30-40-220, 12VAC30-110-1080, Virginia DMAS M03/M07/M08; "
        "hybrid 300% special income cap and medically needy spenddown with "
        "locality Groups I-III; acute hospital stays use incurred-only "
        "spenddown without care projection), "
        "and Pennsylvania aged, blind, or disabled NF/ICF-IID residents "
        "(55 Pa. Code §§ 181.71, 181.14, 181.281; hybrid 300% special income "
        "cap and 6-month MNO spenddown; acute hospital inpatient stays fail "
        "closed) route to SPECIAL_INCOME (or INSTITUTIONAL_MEDICALLY_NEEDY "
        "for over-cap medically needy states) for individual budgets. For New "
        "Jersey and Colorado, "
        "setting models nursing-facility residents only: acute general and "
        "Class A special hospitals excluded from New Jersey's cap under "
        "N.J.A.C. 10:71-3.14 and hospital stays outside Colorado's over-cap "
        "Income Trust route under 10 CCR 2505-10 § 8.100.7.A are unmodeled, "
        "so the institutional setting should not be used for hospitalized "
        "applicants in those states. New Jersey spouses in the same "
        "institution (N.J.A.C. 10:71-5.4(b)(2)(ii)) are also unmodeled and "
        "fail closed when flagged via "
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility. "
        "HCBS pathways are modeled only for Washington's "
        "source-named COPES, New Freedom, and Residential Support waivers; "
        "their enabled flags exist for reform analysis, so the disabled "
        "branch is reform-only-reachable. All other states, settings, "
        "waivers, and unsupported assistance-unit sizes are unmodeled. "
        "Aged, blind, or disabled status is an annual input, so it cannot "
        "change within a year on this monthly screen. The setting input is "
        "independent of is_in_medicaid_facility; populating only that "
        "variable leaves the setting UNKNOWN and the pathway unmodeled. "
        "Washington applies represented WAC 182-513-1340 source "
        "exclusions before comparing income with its special income "
        "limit, as required by WAC 182-513-1317(2)."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.236",
        "https://www.law.cornell.edu/cfr/text/42/435.1005",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=1",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1317",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1505",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-5-6",
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_71%20%20MEDICAID%20ONLY.PDF#page=240",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.1",
        "https://www.medicaid.gov/medicaid/spa/downloads/OH-24-0013.pdf#page=51",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=313642",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-155-0250",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.10",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2141/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1-1",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=47",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-406",
        "https://www.medicaid.gov/sites/default/files/2022-10/az-hccc-ca-10142022.pdf#page=22",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:14",
        "https://sdlegislature.gov/Rules/Administrative/67:46:03:03",
        "https://www.akleg.gov/basis/statutes.asp?media=print&secStart=47.07.020&secEnd=47.07.020",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.502",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=26",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        from policyengine_us.tools.ltss_mn_inputs import ltss_setting_at

        state = person.household("state_code", period)
        states = state.possible_values
        setting = ltss_setting_at(person, period)
        settings = setting.possible_values
        waiver = person("medicaid_ltss_waiver", period)
        waivers = waiver.possible_values
        assistance_unit_size = person("medicaid_ltss_assistance_unit_size", period)
        income = person("medicaid_ltss_individual_countable_income", period)
        special_income_limit = person("medicaid_ltss_special_income_limit", period)
        aged_blind_disabled = person("is_ssi_aged_blind_disabled", period.this_year)
        # 42 U.S.C. § 1382c(a)(1)(A), Wyoming Medicaid Rules ch. 18 § 8(a)(i),
        # Virginia DMAS M0310.105, and 55 Pa. Code §§ 141.81(c)(3)(i), 181.41-.42:
        # SSI-related aged categories in WY, VA, and PA attain age 65 on the
        # first day of the calendar month of the 65th birthday. Only suppress
        # aged inference when annual age >= 65 (or birth_year-only) has not yet
        # reached 65 in the queried month — never clearing explicit
        # is_ssi_aged_blind_disabled=True for applicants under age 65.
        b8_age_state = (
            (state == states.PA) | (state == states.WY) | (state == states.VA)
        )
        _pa_eff_age = np.asarray(person("age", period.this_year), dtype=np.float64)
        _wy_jan1_dec = np.zeros(person.count, dtype=bool)
        _wy_day1_prev_mo = np.zeros(person.count, dtype=bool)
        _wy_attains_mid_month = np.zeros(person.count, dtype=bool)
        if np.any(b8_age_state):
            _pa_yr = period.this_year
            _pa_bm = person("social_security_birth_month", _pa_yr)
            _pa_bd = person("social_security_birth_day", _pa_yr)
            _pa_age_yr = person("age", _pa_yr)
            _pa_by_exp = np.asarray(
                person("medicaid_ltss_birth_year_explicit_marker", _pa_yr), dtype=bool
            )
            _pa_age_exp = np.asarray(
                person("medicaid_ltss_age_explicit_marker", _pa_yr), dtype=bool
            )
            _pa_eff_age = np.asarray(_pa_age_yr, dtype=np.float64)
            _pa_ann_eff_age = np.asarray(_pa_age_yr, dtype=np.float64)
            _pa_cm = period.start.month
            _pa_only_by = _pa_by_exp & ~_pa_age_exp
            # 20 C.F.R. § 416.120(c)(4) & WY State Plan Att. 2.6-A p. 41:
            # in Wyoming, a birthday on the 1st of a month attains age 65 on
            # the last day of the prior calendar month (qualifying for the full
            # prior calendar month under WY's full-month election).
            _wy_day1_shift = (state == states.WY) & (_pa_bm > 0) & (_pa_bd == 1)
            _pa_att_bm = np.where(_wy_day1_shift, _pa_bm - 1, _pa_bm)
            if np.any(_pa_only_by):
                _pa_by = person("birth_year", _pa_yr)
                _pa_use_by = _pa_only_by & (_pa_by > 0)
                _pa_raw = np.where(_pa_use_by, period.start.year - _pa_by, _pa_eff_age)
                _pa_ann_eff_age = np.where(_pa_use_by, _pa_raw, _pa_ann_eff_age)
                _pa_ebm = np.where(_pa_bm > 0, _pa_att_bm, 7)
                _pa_bef = _pa_cm < _pa_ebm
                _pa_eff_age = np.where(_pa_use_by & _pa_bef, _pa_raw - 1, _pa_raw)
            if np.any(_pa_bm > 0):
                _pa_has_bm = (_pa_bm > 0) & ~_pa_only_by
                _pa_bef_a = _pa_cm < _pa_att_bm
                _pa_eff_age = np.where(
                    _pa_has_bm & _pa_bef_a, _pa_eff_age - 1, _pa_eff_age
                )
            # 20 C.F.R. § 416.120(c)(4) & WY full-month election: a 1st-of-month
            # birthday attains the next age on the last day of the prior month
            # (e.g., Jan 1 on Dec 31; Jul 1 on Jun 30), qualifying for the full
            # prior month for age-65 attainment and retaining age-21 IMD
            # continuation for the qualifying prior partial month (days 1..end-1).
            _wy_jan1_dec = _wy_day1_shift & (_pa_bm == 1) & (_pa_cm == 12)
            _wy_day1_prev_mo = _wy_day1_shift & (
                ((_pa_bm == 1) & (_pa_cm == 12))
                | ((_pa_bm > 1) & (_pa_cm == _pa_bm - 1))
            )
            # 42 U.S.C. § 1396d(h)(1)(C) & WY full-month ABD election (State
            # Plan Att. 2.6-A p. 41): a continuing IMD resident born on day >= 3
            # of the queried month attains age 22 on day (bd - 1) >= 2 and has
            # qualifying under-22 service days 1..(bd - 2) in that month.
            _wy_eff_bd = np.where(_pa_bd > 0, _pa_bd, 15)
            _wy_attains_mid_month = (
                (state == states.WY)
                & (_pa_bm > 0)
                & (_pa_cm == _pa_bm)
                & (_wy_eff_bd >= 3)
            )
            if np.any(_wy_jan1_dec):
                _pa_eff_age = np.where(_wy_jan1_dec, _pa_eff_age + 1, _pa_eff_age)
            _pa_sim = getattr(person, "simulation", None)
            _pa_bn = (
                getattr(_pa_sim, "branch_name", "default")
                if _pa_sim is not None
                else "default"
            )
            _pa_abd_h = (
                person.get_holder("is_ssi_aged_blind_disabled")
                if _pa_sim is not None
                else None
            )
            _pa_abd_neutralized = bool(
                _pa_abd_h is not None
                and getattr(_pa_abd_h.variable, "is_neutralized", False)
            )
            _pa_abd_has_in = (
                (not _pa_abd_neutralized)
                and _pa_abd_h is not None
                and _pa_yr
                in (
                    set(_pa_abd_h.get_input_periods(branch_name=_pa_bn))
                    & set(_pa_abd_h.get_known_periods(branch_name=_pa_bn))
                )
            )
            _pa_mk_h = (
                person.get_holder("medicaid_ltss_abd_explicit_marker")
                if _pa_sim is not None
                else None
            )
            _pa_has_mk_in = (
                _pa_abd_has_in
                and _pa_mk_h is not None
                and _pa_yr
                in (
                    set(_pa_mk_h.get_input_periods(branch_name=_pa_bn))
                    & set(_pa_mk_h.get_known_periods(branch_name=_pa_bn))
                )
            )
            _pa_abd_exp_mk = (
                np.asarray(
                    person("medicaid_ltss_abd_explicit_marker", _pa_yr), dtype=bool
                )
                if _pa_has_mk_in
                else np.zeros(person.count, dtype=bool)
            )
            _pa_is_blind = np.asarray(person("is_blind", _pa_yr), dtype=bool)
            _pa_is_ssi_dis = np.asarray(person("is_ssi_disabled", _pa_yr), dtype=bool)
            # Resolve per-row explicit ABD provenance BEFORE the pre-65 age
            # gate so neutralizing medicaid_ltss_abd_explicit_marker never
            # strips an explicit under-65 is_ssi_aged_blind_disabled=True row.
            _pa_abd_row_exp = np.zeros(person.count, dtype=bool)
            if _pa_abd_has_in:
                if _pa_has_mk_in:
                    _pa_abd_row_exp = _pa_abd_exp_mk
                else:
                    _pa_sit = getattr(_pa_sim, "situation_input", None)
                    if not isinstance(_pa_sit, dict):
                        _pa_sit = getattr(_pa_sim, "_ltss_builder_input", None)
                    _pa_sit_ppl = (
                        _pa_sit.get("people", {}) if isinstance(_pa_sit, dict) else {}
                    )
                    _pa_pids = list(getattr(person, "ids", ()))
                    if len(_pa_pids) == person.count and _pa_sit_ppl:
                        from policyengine_core import periods as pe_periods

                        _pa_has_abd_in = np.zeros(person.count, dtype=bool)
                        _pa_any_key = False
                        _pa_raw_def = (
                            getattr(_pa_sim, "default_input_period", None)
                            or getattr(_pa_sim, "_ltss_builder_default_period", None)
                            or getattr(_pa_sim, "default_calculation_period", None)
                        )
                        try:
                            _pa_def_p = (
                                pe_periods.period(str(_pa_raw_def))
                                if _pa_raw_def is not None
                                else None
                            )
                        except Exception:
                            _pa_def_p = None
                        _pa_nb = int(
                            getattr(_pa_sim, "_ltss_base_person_count", 0) or 0
                        )
                        _pa_sit_vals = list(_pa_sit_ppl.values())
                        _pa_axes = (
                            _pa_sit.get("axes") if isinstance(_pa_sit, dict) else None
                        )
                        _pa_has_axes = bool(
                            isinstance(_pa_axes, (list, tuple)) and len(_pa_axes) > 0
                        )
                        _pa_use_mod = (
                            _pa_nb > 0
                            and _pa_nb == len(_pa_sit_vals)
                            and person.count % _pa_nb == 0
                        )
                        for _i_p, _pid_p in enumerate(_pa_pids):
                            if _pa_use_mod and (person.count > _pa_nb or _pa_has_axes):
                                _pd_p = _pa_sit_vals[_i_p % _pa_nb]
                            else:
                                _pd_p = _pa_sit_ppl.get(_pid_p)
                                if _pd_p is None and _pa_use_mod:
                                    _pd_p = _pa_sit_vals[_i_p % _pa_nb]
                            if (
                                not isinstance(_pd_p, dict)
                                or "is_ssi_aged_blind_disabled" not in _pd_p
                            ):
                                continue
                            _raw_abd = _pd_p.get("is_ssi_aged_blind_disabled")
                            if _raw_abd is None:
                                continue
                            if isinstance(_raw_abd, dict):
                                for _ka, _va in _raw_abd.items():
                                    if _va is None:
                                        continue
                                    try:
                                        _kp = pe_periods.period(str(_ka))
                                    except Exception:
                                        continue
                                    if (
                                        _kp == _pa_yr
                                        or _kp.contains(_pa_yr)
                                        or _pa_yr.contains(_kp)
                                    ):
                                        _pa_has_abd_in[_i_p] = True
                                        _pa_any_key = True
                                        break
                            elif _pa_def_p is None or (
                                _pa_def_p == _pa_yr
                                or _pa_def_p.contains(_pa_yr)
                                or _pa_yr.contains(_pa_def_p)
                            ):
                                _pa_has_abd_in[_i_p] = True
                                _pa_any_key = True
                        if isinstance(_pa_axes, (list, tuple)) and _pa_nb > 0:
                            for _ax_g in _pa_axes:
                                if not isinstance(_ax_g, (list, tuple)):
                                    continue
                                for _ax in _ax_g:
                                    if (
                                        isinstance(_ax, dict)
                                        and _ax.get("name")
                                        == "is_ssi_aged_blind_disabled"
                                    ):
                                        try:
                                            _ax_p = pe_periods.period(
                                                str(_ax.get("period") or _pa_raw_def)
                                            )
                                        except Exception:
                                            _ax_p = None
                                        if _ax_p is not None and (
                                            _ax_p == _pa_yr
                                            or _ax_p.contains(_pa_yr)
                                            or _pa_yr.contains(_ax_p)
                                        ):
                                            _ai = int(_ax.get("index", 0))
                                            if 0 <= _ai < _pa_nb:
                                                _pa_has_abd_in[_ai::_pa_nb] = True
                                                _pa_any_key = True
                        _pa_pb_anc = _pa_sim
                        _pa_pb_seen = set()
                        _pa_pb_bns = []
                        while (
                            _pa_pb_anc is not None and id(_pa_pb_anc) not in _pa_pb_seen
                        ):
                            _pa_pb_seen.add(id(_pa_pb_anc))
                            _pa_pb_bns.append(
                                getattr(_pa_pb_anc, "branch_name", "default")
                            )
                            _pa_pb_anc = getattr(
                                _pa_pb_anc, "parent_branch", None
                            ) or getattr(_pa_pb_anc, "parent_simulation", None)
                        if "default" not in _pa_pb_bns:
                            _pa_pb_bns.append("default")
                        _pa_pb_rec = getattr(_pa_abd_h, "_ltss_post_build_inputs", None)
                        if isinstance(_pa_pb_rec, set):
                            for _pb_bn, _pb_p in _pa_pb_rec:
                                if _pb_bn in _pa_pb_bns and (
                                    _pb_p == _pa_yr
                                    or _pb_p.contains(_pa_yr)
                                    or _pa_yr.contains(_pb_p)
                                ):
                                    _pa_has_abd_in[:] = True
                                    _pa_any_key = True
                                    break
                        _pa_abd_row_exp = (
                            _pa_has_abd_in
                            if _pa_any_key
                            else np.ones(person.count, dtype=bool)
                        )
                    else:
                        _pa_abd_row_exp = np.ones(person.count, dtype=bool)
            _pa_not_yet_65 = (
                b8_age_state
                & ((_pa_bm > 0) | _pa_only_by)
                & (_pa_eff_age < 65)
                & ((_pa_ann_eff_age >= 65) | _pa_only_by)
                & (~(_pa_abd_row_exp & aged_blind_disabled & (_pa_ann_eff_age < 65)))
                & (~_pa_is_blind)
                & (~_pa_is_ssi_dis)
            )
            aged_blind_disabled = where(_pa_not_yet_65, False, aged_blind_disabled)
            _pa_need_restore = b8_age_state & (
                (_pa_only_by & (_pa_eff_age >= 65))
                | (_wy_jan1_dec & (_pa_eff_age >= 65))
                | (
                    _pa_abd_has_in
                    & ((_pa_eff_age >= 65) | _pa_is_blind | _pa_is_ssi_dis)
                )
            )
            if np.any(_pa_need_restore):
                _pa_abd_exp_false = _pa_abd_row_exp & (~aged_blind_disabled)
                aged_blind_disabled = where(
                    _pa_need_restore & (~_pa_abd_exp_false),
                    True,
                    aged_blind_disabled,
                )

        institutional = (setting == settings.INSTITUTIONAL) & (waiver == waivers.NONE)
        washington_hcbs = (setting == settings.HCBS) & (
            ((waiver == waivers.WA_COPES) & p.wa.waivers.copes.enabled)
            | ((waiver == waivers.WA_NEW_FREEDOM) & p.wa.waivers.new_freedom.enabled)
            | ((waiver == waivers.WA_RSW) & p.wa.waivers.rsw.enabled)
        )

        texas_or_delaware_institutional = (
            institutional
            & aged_blind_disabled
            & ((state == states.TX) | (state == states.DE))
            & ((assistance_unit_size == 1) | (assistance_unit_size == 2))
        )
        # 441 IAC 75.82(2)(b)-(c), (4)(c)-(d) & 42 CFR 435.602:
        # - Iowa combines institutionalized spouses only when they share the
        #   same room (ia_medicaid_ltss_spouses_share_same_room) or during the
        #   actual calendar month of institutional admission/separation
        #   (medicaid_ltss_is_month_of_institutional_admission); spouses living
        #   in separate rooms (even within the same facility) or separate
        #   facilities after the entry month—including delayed first
        #   applications—are budgeted individually.
        # - South Carolina combines institutionalized spouses in the same
        #   facility or during the physical entry/separation month
        #   (medicaid_ltss_is_month_of_institutional_admission), not on a
        #   delayed first application in a later month.
        is_admission_month = person(
            "medicaid_ltss_is_month_of_institutional_admission", period
        )
        same_facility_unmodeled_couple = (person.marital_unit.nb_persons() == 2) & (
            (
                (
                    (state == states.NJ)
                    | (state == states.GA)
                    | (state == states.KY)
                    | (state == states.NV)
                    | (state == states.SC)
                    | (state == states.WY)
                    | (state == states.PA)
                )
                & person.marital_unit(
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
                    period,
                )
            )
            | ((state == states.KY) & (person.marital_unit.sum(institutional) == 2))
            | (
                (state == states.IA)
                & (
                    person.marital_unit(
                        "ia_medicaid_ltss_spouses_share_same_room", period
                    )
                    | (
                        person.marital_unit.any(is_admission_month)
                        & (person.marital_unit.sum(institutional) == 2)
                    )
                )
            )
            | (
                (state == states.SC)
                & person.marital_unit.any(is_admission_month)
                & (person.marital_unit.sum(institutional) == 2)
            )
        )
        # Iowa Code § 633C.3(3): ICF/IID, specialized nursing-facility care,
        # PMIC, and state MHI use distinct MAIT ceilings; fail closed.
        ia_unmodeled_icf_iid = (state == states.IA) & (
            person("ia_medicaid_ltss_is_icf_iid", period)
            | person("ia_medicaid_ltss_is_specialized_facility_care", period)
        )
        # Iowa 441 IAC 75.6(4)(b) (adult resource methodology starts at age 21
        # with no marital exception), Nevada MAM E-245.2.1 (parental resource
        # deeming runs through the month an unmarried child turns 18 and ceases
        # the following month), and South Carolina Reg. 126-365(H) / 20 CFR
        # 416.1202 / SSA POMS SI 00601.009 (entry-month parental resource
        # deeming for unmarried minors runs through the month of attaining age
        # 18 in the physical month of admission, not delayed first
        # applications): fail closed as UNMODELED.
        monthly_age = person("monthly_age", period)
        birth_month = person("social_security_birth_month", period.this_year)
        birth_day = person("social_security_birth_day", period.this_year)
        cur_month = period.start.month
        in_year_of_18 = (monthly_age >= 18) & (monthly_age < 19)
        # Under 20 CFR 416.120(c)(4) and SSA POMS SI 01310.115, an individual
        # born on the 1st of a month attains age 18 on the last day of the
        # preceding month, so parental deeming has already ended by the birth
        # month.
        born_first_of_cur_month = (birth_month == cur_month) & (birth_day == 1)
        nv_sc_minor_deemable_age = (monthly_age < 18) | (
            in_year_of_18
            & (
                (birth_month == 0)
                | (birth_month > cur_month)
                | ((birth_month == cur_month) & ~born_first_of_cur_month)
            )
        )
        ia_nv_sc_unmodeled_minor = ((state == states.IA) & (monthly_age < 21)) | (
            (person.marital_unit.nb_persons() == 1)
            & is_admission_month
            & ((state == states.NV) | (state == states.SC))
            & nv_sc_minor_deemable_age
        )
        # AR DHS MS E-502: when both spouses enter a nursing facility, the
        # $3,000 couple resource standard applies for the month of entry
        # (unmodeled couple budget), while post-entry months—including delayed
        # first applications—evaluate each spouse individually against $2,000.
        ar_entry_month_unmodeled_couple = (
            (state == states.AR)
            & (person.marital_unit.nb_persons() == 2)
            & (
                person.marital_unit(
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
                    period,
                )
                | (person.marital_unit.sum(institutional) == 2)
            )
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("ar_medicaid_ltss_is_month_of_institutional_entry", period)
        )
        # OAC 317:35-9-65 and 317:35-7-36: Oklahoma deems parental income and
        # resources through the month of separation for unmarried minors under
        # age 18 entering NF/ICF-IID from the parental home outside TEFRA.
        ok_unmodeled_entry_month_minor = (
            (state == states.OK)
            & (person("age", period.this_year) < 18)
            & (person.marital_unit.nb_persons() == 1)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("ok_medicaid_ltss_is_month_of_separation_from_parents", period)
        )
        # 907 KAR 20:040 § 1 and Kentucky DCBS MS 1820: parental income and
        # resources are deemed in the separation month (and applicable
        # retroactive months) for unmarried minors under age 18.
        ky_unmodeled_entry_month_minor = (
            (state == states.KY)
            & (person("age", period.this_year) < 18)
            & (person.marital_unit.nb_persons() == 1)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("ky_medicaid_ltss_is_month_of_separation_from_parents", period)
        )
        # 907 KAR 20:005 § 1(3)(c)3: Kentucky ICF/IID institutional income
        # eligibility compares income against the cost of care rather than the
        # 300% special income limit.
        ky_unmodeled_icf_iid = (state == states.KY) & person(
            "ky_medicaid_ltss_is_icf_iid", period
        )
        sd_same_month_unmodeled_couple = (
            (state == states.SD)
            & (person.marital_unit.nb_persons() == 2)
            & person.marital_unit(
                "sd_medicaid_ltss_spouses_begin_services_in_same_month",
                period,
            )
        )
        # ARSD 67:46:04:10(2)-(3), ARSD 67:46:05:42(2)-(3), and South Dakota
        # Medicaid State Plan Attachment 2.6-A p. 21: South Dakota deems
        # parental/stepparental income and resources in the calendar month of
        # institutional entry for unmarried children under age 21 (including
        # disabled children ages 18-20) unless born in a hospital and
        # continuously hospitalized for 30+ consecutive days from birth. Fail
        # closed for unmodeled entry-month child cases; model post-entry
        # continuing months, delayed first applications in later months, and
        # qualifying newborns individually.
        sd_unmodeled_entry_month_minor = (
            (state == states.SD)
            & (person("age", period.this_year) < 21)
            & (person.marital_unit.nb_persons() == 1)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("sd_medicaid_ltss_is_month_of_institutional_entry", period)
            & ~person(
                "sd_medicaid_ltss_child_continuously_hospitalized_from_birth",
                period,
            )
        )
        from policyengine_us.tools.ltss_mn_inputs import ltss_is_hospital_inpatient_at

        hosp_inpatient = ltss_is_hospital_inpatient_at(person, period, parameters)
        unmodeled_hospital_inpatient = (
            (state == states.NJ)
            | (state == states.GA)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.OK)
            | (state == states.AR)
            | (state == states.IA)
            | (state == states.PA)
        ) & hosp_inpatient
        # IDAPA 16.03.05.762: for a non-FSI married couple (no community
        # spouse) where either spouse receives SSI/AABD cash or has an
        # approved SSI/AABD application, income and resources are mutually
        # available in the separation month (unmodeled couple SSI budget);
        # fail closed for entry-month cases and model post-separation
        # continuing months individually without CP splitting.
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
        if np.any(state == states.ID):
            try:
                id_aabd_value = person("id_aabd", period)
            except AttributeError:
                id_aabd_value = np.zeros_like(income)
                _sh = getattr(person.simulation, "_store_history", None)
                if _sh is not None:
                    from policyengine_core.data_storage.store_history import (
                        next_sequence_number,
                    )

                    _sh.record_store("id_aabd", period, next_sequence_number())
        else:
            id_aabd_value = np.zeros_like(income)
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
                id_receives_ssi_value = np.zeros_like(income, dtype=bool)
                _sh = getattr(person.simulation, "_store_history", None)
                if _sh is not None:
                    from policyengine_core.data_storage.store_history import (
                        next_sequence_number,
                    )

                    _sh.record_store("receives_ssi", period, next_sequence_number())
        else:
            id_receives_ssi_value = np.zeros_like(income, dtype=bool)
        receives_ssi_reformed = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            var_obj = person.simulation.tax_benefit_system.variables.get("receives_ssi")
            base_obj = _baseline_system.variables.get("receives_ssi")
            if var_obj is None or base_obj is None:
                receives_ssi_reformed = True
            else:
                var_fn = var_obj.get_formula(period)
                base_fn = base_obj.get_formula(period)
                receives_ssi_reformed = var_fn is not base_fn and (
                    var_fn is None
                    or base_fn is None
                    or getattr(var_fn, "__code__", None)
                    != getattr(base_fn, "__code__", None)
                )
        id_receives_ssi = (
            id_receives_ssi_value
            if (receives_ssi_has_period_input or receives_ssi_reformed)
            else False
        )
        id_non_fsi_ssi_mandatory = person.marital_unit.any(
            (person("medicaid_ltss_ssi_income", period) > 0)
            | id_receives_ssi
            | id_aabd_explicit
            | person(
                "id_medicaid_ltss_receives_aabd_cash_or_approved_ssi_aabd",
                period,
            )
        )
        id_explicit_cp = person.marital_unit(
            "id_medicaid_ltss_elects_community_property_method", period
        )
        # IDAPA Table 733 & §§ 761-767: in the separation month of an initial
        # application for two institutionalized spouses (no community spouse),
        # IDAPA requires a $3,000 couple resource budget even when community-
        # property income budgeting is elected, so all separation-month non-FSI
        # two-spouse couples fail closed as UNMODELED.
        id_unmodeled_separation_month_couple = (
            (state == states.ID)
            & ~person("medicaid_ltss_has_community_spouse", period)
            & (person.marital_unit.nb_persons() == 2)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("id_medicaid_ltss_applying_in_separation_month", period)
        )
        # WY Medicaid Rule ch. 18 § 8(c)(ii) & 20 CFR § 416.1165 / POL M901 #14:
        # Wyoming considers available parental income through the calendar month
        # of institutional separation for unmarried minors under age 18—including
        # the calendar month the applicant turns 18 (subject to 20 CFR
        # 416.120(c)(4) 1st-of-month attainment; unmodeled -> UNMODELED). Check
        # birth_year alongside monthly_age so callers supplying birth_year
        # without explicit age still fail closed.
        wy_minor_age = nv_sc_minor_deemable_age
        if np.any(state == states.WY):
            wy_by_exp = np.asarray(
                person("medicaid_ltss_birth_year_explicit_marker", period.this_year),
                dtype=bool,
            )
            if np.any(wy_by_exp):
                wy_by = person("birth_year", period.this_year)
                wy_has_by = wy_by_exp & (wy_by > 0)
                wy_yr_age = period.start.year - wy_by
                wy_bm = person("social_security_birth_month", period.this_year)
                wy_bd = person("social_security_birth_day", period.this_year)
                wy_cur_m = period.start.month
                wy_first_of_m = (wy_bm == wy_cur_m) & (wy_bd == 1)
                wy_by_minor = (wy_yr_age < 18) | (
                    (wy_yr_age == 18)
                    & (
                        (wy_bm == 0)
                        | (wy_bm > wy_cur_m)
                        | ((wy_bm == wy_cur_m) & ~wy_first_of_m)
                    )
                )
                wy_minor_age = np.where(wy_has_by, wy_by_minor, wy_minor_age)
        # WY EOM M901 § 14 exempts disabled minors actually receiving
        # Wyoming EOM M901 § 14 exempts minors actively receiving SSI while
        # institutionalized (explicit monthly `ssi` > 0 for the institutional
        # month, never auto-simulated community SSI or prior-admission annual
        # `ssi_reported`) from entry-month parental income deeming.
        wy_ssi_explicit = np.zeros_like(aged_blind_disabled, dtype=bool)
        if np.any(state == states.WY):
            _wy_sim = getattr(person, "simulation", None)
            _wy_bn = getattr(_wy_sim, "branch_name", "default")
            if _wy_sim is not None:
                _ssi_h = person.get_holder("ssi")
                _ssi_in_ps = (
                    set(_ssi_h.get_input_periods(branch_name=_wy_bn))
                    if _ssi_h is not None
                    else set()
                )
                if period in _ssi_in_ps:
                    wy_ssi_explicit = wy_ssi_explicit | (person("ssi", period) > 0)
        wy_unmodeled_entry_month_minor = (
            (state == states.WY)
            & wy_minor_age
            & (~wy_ssi_explicit)
            & (person.marital_unit.nb_persons() == 1)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("wy_medicaid_ltss_is_month_of_separation_from_parents", period)
        )
        # Wyoming approved hospice election (42 U.S.C. § 1396a(a)(10)(A)(ii)(VII);
        # WY State Plan Section 2) requires eligibility through a principal
        # group (ABD) if institutionalized; hospice election alone is not a
        # standalone non-ABD category.
        # Wyoming State Hospital (IMD) inpatient psychiatric coverage under
        # 42 U.S.C. § 1396d(a)(14), (16), (B), (h)(1)(C) and Wyoming State
        # Plan Attachment 3.1-A Item 16 / S13 applies to ages < 21 (plus age
        # 21 continuing qualifying treatment begun before age 21 until age 22)
        # or >= 65; other ages 21-64 fail closed as UNMODELED.
        # Under 42 U.S.C. § 1396d(h)(1)(C) and Wyoming's full-month ABD election
        # (WY State Plan Att. 2.6-A p. 41), a continuing resident born January 1
        # who attains age 22 on December 31 retains SPECIAL_INCOME for the
        # qualifying December 1-30 partial month (cutoff applies from attainment).
        wy_imd_age_21_continuation = (
            (_pa_eff_age >= 21)
            & (
                (_pa_eff_age < 22)
                | ((_pa_eff_age == 22) & (_wy_day1_prev_mo | _wy_attains_mid_month))
            )
            & person("wy_medicaid_ltss_imd_continuing_from_before_age_21", period)
        )
        # Batch 8 R49 P2 #5 & R50 P2 #4: Under 42 U.S.C. § 1396d(h)(1)(C) and
        # Wyoming's full-month ABD election (WY State Plan Att. 2.6-A p. 41),
        # a patient who attains age 21 mid-month (or on the last day of the
        # prior month for a 1st-of-month birthday) qualifies for SPECIAL_INCOME
        # in that birthday month when continuation=False ONLY if the stay
        # actually included qualifying pre-age-21 service days (either carried
        # in from an active prior-month under-21 State Hospital inpatient stay
        # or explicitly flagged via wy_medicaid_ltss_imd_has_pre_age_21_service_days).
        # A first admission AFTER turning 21 (e.g. born July 15, admitted July 20)
        # has no pre-age-21 service days and fails closed as UNMODELED.
        _wy_pre21_flag = np.asarray(
            person("wy_medicaid_ltss_imd_has_pre_age_21_service_days", period),
            dtype=bool,
        )
        # Batch 8 R51 P2 #6: Do NOT infer pre-age-21 service days from a
        # separate prior-month (e.g. June) stay if the caller explicitly set
        # wy_medicaid_ltss_imd_has_pre_age_21_service_days at `period` (e.g.
        # False) OR explicitly marked `period` as an initial determination
        # (a new July admission rather than a continuation of the June stay).
        _wy_pre21_explicit = np.zeros_like(aged_blind_disabled, dtype=bool)
        _wy_sim = getattr(person, "simulation", None)
        _wy_bn = (
            getattr(_wy_sim, "branch_name", "default")
            if _wy_sim is not None
            else "default"
        )
        if _wy_sim is not None:
            _wy_sit = getattr(_wy_sim, "situation_input", None) or getattr(
                _wy_sim, "_ltss_builder_input", None
            )
            _wy_vis_bns = {_wy_bn}
            _wy_def_p = str(getattr(_wy_sim, "_ltss_builder_default_period", "") or "")
            _wy_anc = getattr(_wy_sim, "parent_branch", None)
            _wy_seen = {id(_wy_sim)}
            while _wy_anc is not None and id(_wy_anc) not in _wy_seen:
                _wy_seen.add(id(_wy_anc))
                _wy_vis_bns.add(getattr(_wy_anc, "branch_name", "default"))
                if not _wy_def_p:
                    _wy_def_p = str(
                        getattr(_wy_anc, "_ltss_builder_default_period", "") or ""
                    )
                if _wy_sit is None:
                    _wy_sit = getattr(_wy_anc, "situation_input", None) or getattr(
                        _wy_anc, "_ltss_builder_input", None
                    )
                _wy_anc = getattr(_wy_anc, "parent_branch", None)

            def _wy_row_exp_at(vn):
                from policyengine_core import periods as _pe_wy

                h_w = person.get_holder(vn)
                if h_w is None or period not in h_w.get_input_periods(
                    branch_name=_wy_bn
                ):
                    return np.zeros(person.count, dtype=bool)
                rec_w = getattr(h_w, "_ltss_set_inputs", None)
                if rec_w and any(
                    isinstance(bp, tuple)
                    and len(bp) >= 2
                    and bp[0] in _wy_vis_bns
                    and bp[1] == period
                    for bp in rec_w
                ):
                    return np.ones(person.count, dtype=bool)
                if isinstance(_wy_sit, dict) and isinstance(
                    _wy_sit.get("people"), dict
                ):
                    pids_w = list(_wy_sit["people"].keys())
                    if pids_w and (person.count % len(pids_w)) == 0:
                        ps_w = str(period)
                        ys_w = str(period.start.year)
                        def_p_canon = ""
                        if _wy_def_p:
                            try:
                                def_p_canon = str(_pe_wy.period(_wy_def_p))
                            except Exception:
                                def_p_canon = _wy_def_p
                        ax_exp_pids = set()
                        _ax_w = _wy_sit.get("axes")
                        if isinstance(_ax_w, list):
                            for _dg in _ax_w:
                                if not isinstance(_dg, list):
                                    continue
                                for _ai in _dg:
                                    if (
                                        not isinstance(_ai, dict)
                                        or _ai.get("name") != vn
                                    ):
                                        continue
                                    _ap_raw = _ai.get("period") or def_p_canon
                                    try:
                                        _ap_s = (
                                            str(_pe_wy.period(_ap_raw))
                                            if _ap_raw
                                            else ""
                                        )
                                    except Exception:
                                        _ap_s = str(_ap_raw)
                                    if _ap_s in ("", ps_w, ys_w):
                                        _a_idx = _ai.get("index")
                                        if isinstance(
                                            _a_idx, int
                                        ) and 0 <= _a_idx < len(pids_w):
                                            ax_exp_pids.add(pids_w[_a_idx])
                                        else:
                                            ax_exp_pids.add(pids_w[0])
                        fl_w = []
                        for pid_w in pids_w:
                            if pid_w in ax_exp_pids:
                                fl_w.append(True)
                                continue
                            pd_w = _wy_sit["people"].get(pid_w)
                            vm_w = pd_w.get(vn) if isinstance(pd_w, dict) else None
                            if isinstance(vm_w, dict):
                                _hit_w = False
                                for _k_w, _v_w in vm_w.items():
                                    if _v_w is None:
                                        continue
                                    try:
                                        _kp_w = str(_pe_wy.period(_k_w))
                                    except Exception:
                                        _kp_w = str(_k_w)
                                    if _kp_w == ps_w or (
                                        period.unit == "year" and _kp_w == ys_w
                                    ):
                                        _hit_w = True
                                        break
                                fl_w.append(_hit_w)
                            elif vm_w is not None:
                                fl_w.append(
                                    not def_p_canon
                                    or def_p_canon == ps_w
                                    or def_p_canon == ys_w
                                )
                            else:
                                fl_w.append(False)
                        bm_w = np.asarray(fl_w, dtype=bool)
                        rep_w = person.count // len(pids_w)
                        return np.tile(bm_w, rep_w) if rep_w > 1 else bm_w
                return np.ones(person.count, dtype=bool)

            _wy_pre21_explicit = _wy_row_exp_at(
                "wy_medicaid_ltss_imd_has_pre_age_21_service_days"
            )
        _wy_prev_mo_imd = np.zeros_like(aged_blind_disabled, dtype=bool)
        if np.any(
            (state == states.WY)
            & (_pa_eff_age == 21)
            & (_wy_day1_prev_mo | _wy_attains_mid_month)
            & (~_wy_pre21_flag)
            & (~_wy_pre21_explicit)
        ):
            _wy_p_prev = period.offset(-1, "month")
            _wy_prev_mo_imd = np.asarray(
                person("wy_medicaid_ltss_is_state_hospital_inpatient", _wy_p_prev),
                dtype=bool,
            ) & (~_wy_pre21_explicit)
        wy_imd_under_21_partial_month = (
            (_pa_eff_age == 21)
            & (_wy_day1_prev_mo | _wy_attains_mid_month)
            & (_wy_pre21_flag | _wy_prev_mo_imd)
        )
        wy_state_hosp_imd_bar = (
            (state == states.WY)
            & person("wy_medicaid_ltss_is_state_hospital_inpatient", period)
            & (_pa_eff_age >= 21)
            & (_pa_eff_age < 65)
            & (~wy_imd_age_21_continuation)
            & (~wy_imd_under_21_partial_month)
        )
        wy_institutional_category = (
            (state == states.WY) & aged_blind_disabled & (~wy_state_hosp_imd_bar)
        )
        individual_income_cap_institutional = (
            institutional
            & (
                (
                    aged_blind_disabled
                    & (
                        (state == states.NJ)
                        | (state == states.FL)
                        | (state == states.CO)
                        | (state == states.OR)
                        | (state == states.AL)
                        | (state == states.GA)
                        | (state == states.IN)
                        | (state == states.ID)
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
                    )
                )
                | wy_institutional_category
                | (state == states.OH)
                | (state == states.AZ)
            )
            & ~same_facility_unmodeled_couple
            & ~ar_entry_month_unmodeled_couple
            & ~sd_same_month_unmodeled_couple
            & ~sd_unmodeled_entry_month_minor
            & ~ky_unmodeled_entry_month_minor
            & ~ok_unmodeled_entry_month_minor
            & ~wy_unmodeled_entry_month_minor
            & ~ky_unmodeled_icf_iid
            & ~ia_unmodeled_icf_iid
            & ~ia_nv_sc_unmodeled_minor
            & ~unmodeled_hospital_inpatient
            & ~id_unmodeled_separation_month_couple
            & (assistance_unit_size == 1)
        )
        # Washington (WAC 182-513-1317, 182-513-1395), Virginia (DMAS M1460.611,
        # M1460.710; 12VAC30-10-150 excludes ICF/IID from medically needy), and
        # Pennsylvania (55 Pa. Code § 181.11(c), PA LTC Handbook 468.21-468.22)
        # use 300% SSI SPECIAL_INCOME at or below the special income limit and
        # route over-cap applicants to INSTITUTIONAL_MEDICALLY_NEEDY spenddown
        # (no Miller Trust).
        ci_override = person("medicaid_ltss_countable_income_override", period)
        ci_override_res = person(
            "medicaid_ltss_countable_income_override_precision_residual", period
        )
        ci_direct_res = person(
            "medicaid_ltss_countable_income_precision_residual", period
        )
        pathway_income64 = np.where(
            ci_override >= 0,
            np.asarray(ci_override, dtype=np.float32).astype(np.float64)
            + np.asarray(ci_override_res, dtype=np.float32).astype(np.float64),
            np.asarray(income, dtype=np.float32).astype(np.float64),
        )
        countable_h = (
            person.get_holder("medicaid_ltss_countable_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        ci_direct_input = (
            countable_h is not None
            and period in countable_h.get_input_periods(branch_name=branch_name)
        )
        ci_reformed_path = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

            ci_reformed_path = _is_var_reformed(
                person.simulation.tax_benefit_system,
                "medicaid_ltss_countable_income",
                period_obj=period,
            )
        if ci_direct_input or ci_reformed_path:
            direct_ci = np.asarray(
                person("medicaid_ltss_countable_income", period), dtype=np.float32
            ).astype(np.float64)
            if ci_direct_input:
                direct_ci = direct_ci + np.asarray(
                    ci_direct_res, dtype=np.float32
                ).astype(np.float64)
            if ci_reformed_path:
                pathway_income64 = direct_ci
            else:
                pathway_income64 = np.where(
                    ci_override < 0,
                    direct_ci,
                    pathway_income64,
                )
        special_limit64 = np.asarray(special_income_limit, dtype=np.float32).astype(
            np.float64
        )
        # Virginia Families & Children institutional group (DMAS M1460.200,
        # M0330.501, & M0310.105): non-ABD children under age 18 qualify in
        # both NF and ICF/IID with no resource test; unmarried non-ABD
        # individuals ages 18-20 qualify ONLY in an ICF/IID or qualifying
        # foster care / adoption assistance (NOT ordinary NF on age alone)
        # with a $1,000 resource limit. Under DMAS M0310.105, a person meets a
        # maximum-age requirement through the end of their birthday month
        # unless their birthday falls on the 1st of the month (with July 1
        # assigned when only birth year is known).
        va_fc_under_21 = np.zeros_like(aged_blind_disabled, dtype=bool)
        if np.any(state == states.VA):
            va_age = person("age", period.this_year)
            va_has_age_input = np.asarray(
                person("medicaid_ltss_age_explicit_marker", period.this_year),
                dtype=bool,
            )
            va_by_exp = np.asarray(
                person("medicaid_ltss_birth_year_explicit_marker", period.this_year),
                dtype=bool,
            )
            va_has_by_row = np.zeros_like(aged_blind_disabled, dtype=bool)
            if np.any(va_by_exp):
                va_by = person("birth_year", period.this_year)
                va_has_by_row = va_by_exp & (va_by > 0)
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
            va_fc_under_21 = (
                (state == states.VA)
                & va_valid_age
                & (va_eff_age < 21)
                & ((va_eff_age < 18) | va_18_to_20_category)
            )
        medically_needy_modeled_setting = (
            (aged_blind_disabled | va_fc_under_21)
            & (assistance_unit_size == 1)
            & ~same_facility_unmodeled_couple
            & ~unmodeled_hospital_inpatient
            & (
                ((state == states.WA) & (institutional | washington_hcbs))
                | (((state == states.VA) | (state == states.PA)) & institutional)
            )
        )
        va_unmodeled_mn_icf_iid = (state == states.VA) & person(
            "va_medicaid_ltss_is_icf_iid", period
        )
        mn_special_income = medically_needy_modeled_setting & (
            np.round(pathway_income64, 9) <= np.round(special_limit64, 9)
        )
        mn_medically_needy = (
            medically_needy_modeled_setting
            & aged_blind_disabled
            & ~va_unmodeled_mn_icf_iid
            & (np.round(pathway_income64, 9) > np.round(special_limit64, 9))
        )

        return select(
            [
                texas_or_delaware_institutional,
                individual_income_cap_institutional,
                mn_special_income,
                mn_medically_needy,
            ],
            [
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.INSTITUTIONAL_MEDICALLY_NEEDY,
            ],
            default=MedicaidLTSSFinancialPathway.UNMODELED,
        )
