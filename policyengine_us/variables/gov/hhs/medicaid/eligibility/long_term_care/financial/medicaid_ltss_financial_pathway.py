from policyengine_us.model_api import *


def ssdi_active_in_period(person, period):
    """Return True where Title II SSDI entitlement is active in ``period``.

    Uses annual ``social_security_disability`` alongside its entitlement start
    year/month, explicit monthly ``medicaid_ltss_ssdi_entitlement_ended``
    override (when annual SSDI reflects only earlier months of the year), and
    any sub-year ``social_security_disability`` input spans when present.
    """
    ssdi_ent_yr = np.asarray(
        person("social_security_disability_entitlement_year", period.this_year),
        dtype=np.int64,
    )
    ssdi_ent_mo = np.asarray(
        person("social_security_disability_entitlement_month", period.this_year),
        dtype=np.int64,
    )
    entitled_by_start = (
        (ssdi_ent_yr <= 0)
        | (ssdi_ent_yr < period.start.year)
        | ((ssdi_ent_yr == period.start.year) & (ssdi_ent_mo <= period.start.month))
    )
    ssdi_ended = np.asarray(
        person("medicaid_ltss_ssdi_entitlement_ended", period), dtype=bool
    )
    sim = getattr(person, "simulation", None)
    bn = getattr(sim, "branch_name", "default")
    has_active_amt = None
    if sim is not None:
        ssdi_h = person.get_holder("social_security_disability")
        if ssdi_h is not None:
            from policyengine_us.tools.social_security_inputs import (
                _physical_periods,
                _physical_value,
                _source_branches,
            )

            try:
                src_branches = _source_branches(sim, bn)
            except Exception:
                src_branches = (bn,)
            phys_ps = set(_physical_periods(ssdi_h)) | set(
                ssdi_h.get_input_periods(branch_name=bn)
            )
            if phys_ps:
                n_p = person.count
                covering_pos = np.zeros(n_p, dtype=bool)
                any_noncal_for_row = np.zeros(n_p, dtype=bool)
                cal_yr = period.this_year
                for p_in in phys_ps:
                    val_obj = _physical_value(ssdi_h, p_in, src_branches)
                    arr = val_obj.array if val_obj is not None else None
                    if arr is None:
                        arr = ssdi_h.get_array(p_in, branch_name=bn)
                    if arr is None:
                        continue
                    arr_pos = np.asarray(arr, dtype=np.float64) > 0.0
                    if p_in.start <= period.start and p_in.stop >= period.stop:
                        covering_pos |= arr_pos
                    if p_in.start.year <= period.start.year <= p_in.stop.year and (
                        p_in.unit != YEAR or p_in.start != cal_yr.start
                    ):
                        any_noncal_for_row |= arr_pos
                # Per-person fallback to annual calculated SSDI only for rows
                # that did not supply a non-calendar-year / sub-year SSDI
                # period (e.g., formula-derived SSDI or unrelated annual rows).
                if np.any(~covering_pos & ~any_noncal_for_row):
                    ann_pos = (
                        np.asarray(
                            person("social_security_disability", cal_yr),
                            dtype=np.float64,
                        )
                        > 0.0
                    )
                    has_active_amt = np.where(
                        covering_pos,
                        True,
                        np.where(any_noncal_for_row, False, ann_pos),
                    )
                else:
                    has_active_amt = covering_pos
    if has_active_amt is None:
        has_active_amt = (
            np.asarray(
                person("social_security_disability", period.this_year),
                dtype=np.float64,
            )
            > 0.0
        )
    return has_active_amt & entitled_by_start & (~ssdi_ended)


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
        "closed) route to SPECIAL_INCOME for individual budgets. For New "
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
        "Aged, blind, or disabled status uses annual inputs as a baseline, "
        "while MI, WI, and RI also evaluate monthly age attainment (turning "
        "65 within the calendar month in MI/WI or under SSA's day-before "
        "rule in RI), monthly SGA/IRWE, and monthly SSI status on this "
        "screen. The setting input is "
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
        state = person.household("state_code", period)
        states = state.possible_values
        setting = person("medicaid_ltss_setting", period)
        settings = setting.possible_values
        waiver = person("medicaid_ltss_waiver", period)
        waivers = waiver.possible_values
        assistance_unit_size = person("medicaid_ltss_assistance_unit_size", period)
        income = person("medicaid_ltss_individual_countable_income", period)
        special_income_limit = person("medicaid_ltss_special_income_limit", period)
        try:
            aged_blind_disabled = person("is_ssi_aged_blind_disabled", period.this_year)
        except AttributeError:
            aged_blind_disabled = person("is_ssi_aged", period.this_year) | person(
                "is_blind", period.this_year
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
        both_institutional = person.marital_unit.sum(institutional) == 2
        both_in_institution = (
            person.marital_unit.sum(setting == settings.INSTITUTIONAL) == 2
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
                    | (state == states.VA)
                    | (state == states.PA)
                    | (state == states.LA)
                    | (state == states.WV)
                    | (state == states.MD)
                )
                & person.marital_unit(
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
                    period,
                )
            )
            | (((state == states.KY) | (state == states.RI)) & both_institutional)
            | ((state == states.WV) & both_in_institution)
            | (
                (state == states.IA)
                & (
                    person.marital_unit(
                        "ia_medicaid_ltss_spouses_share_same_room", period
                    )
                    | (person.marital_unit.any(is_admission_month) & both_institutional)
                )
            )
            | (
                (state == states.SC)
                & person.marital_unit.any(is_admission_month)
                & both_institutional
            )
            | (
                (state == states.NC)
                & person.marital_unit(
                    "nc_medicaid_ltss_spouses_share_same_room", period
                )
            )
            | (
                (state == states.KS)
                & person.marital_unit.any(
                    person("ks_medicaid_ltss_is_month_of_institutional_entry", period)
                )
                & both_institutional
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
        unmodeled_hospital_inpatient = (
            (state == states.NJ)
            | (state == states.GA)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.OK)
            | (state == states.AR)
            | (state == states.IA)
            | (state == states.PA)
            | (state == states.MO)
            | (state == states.IL)
        ) & person("medicaid_ltss_is_hospital_inpatient", period)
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
        # WY POL M901 #14: Wyoming considers available parental income in the
        # calendar month of institutional admission/separation for unmarried
        # minors under age 18 (unmodeled parental deeming -> UNMODELED).
        wy_unmodeled_entry_month_minor = (
            (state == states.WY)
            & (monthly_age < 18)
            & (person.marital_unit.nb_persons() == 1)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("wy_medicaid_ltss_is_month_of_separation_from_parents", period)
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
                        | (state == states.WY)
                    )
                )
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
        # M1460.710), and Pennsylvania (55 Pa. Code § 181.11(c), PA LTC
        # Handbook 468.21-468.22) use 300% SSI SPECIAL_INCOME at or below the
        # special income limit and route over-cap applicants to
        # INSTITUTIONAL_MEDICALLY_NEEDY spenddown (no Miller Trust).
        ci_override = person("medicaid_ltss_countable_income_override", period)
        ci_override_res = person(
            "medicaid_ltss_countable_income_override_precision_residual", period
        )
        ci_direct_res = person(
            "medicaid_ltss_countable_income_precision_residual", period
        )
        pw_sim = getattr(person, "simulation", None)
        from policyengine_us.tools.ltss_mn_inputs import (
            eval_reformed_sparse_var_core,
            is_var_inactive,
        )

        _reformed_ci_pw = eval_reformed_sparse_var_core(
            person,
            period,
            parameters,
            "medicaid_ltss_countable_income",
            branch_name=branch_name,
        )
        _reformed_ind_pw = eval_reformed_sparse_var_core(
            person,
            period,
            parameters,
            "medicaid_ltss_individual_countable_income",
            branch_name=branch_name,
        )
        ci_abol_pw = is_var_inactive(
            pw_sim, parameters, period, "medicaid_ltss_countable_income"
        )
        ci_reformed_pw = _reformed_ci_pw is not None or _reformed_ind_pw is not None
        countable_h = (
            person.get_holder("medicaid_ltss_countable_income")
            if pw_sim is not None
            else None
        )
        direct_ci_pw = (
            countable_h is not None
            and period in countable_h.get_input_periods(branch_name=branch_name)
        )
        if _reformed_ci_pw is not None:
            b10_ci_reform_state = (
                (state == states.LA)
                | (state == states.WV)
                | (state == states.MD)
                | (state == states.KS)
                | (state == states.CT)
                | (state == states.IL)
                | (state == states.ME)
            )
            base_pw_inc = np.where(b10_ci_reform_state, _reformed_ci_pw, income)
        elif _reformed_ind_pw is not None:
            b10_ci_reform_state = (
                (state == states.LA)
                | (state == states.WV)
                | (state == states.MD)
                | (state == states.KS)
                | (state == states.CT)
                | (state == states.IL)
                | (state == states.ME)
            )
            base_pw_inc = np.where(b10_ci_reform_state, _reformed_ind_pw, income)
        else:
            base_pw_inc = income
        # Never let a preprocessed medicaid_ltss_countable_income_override
        # companion override an abolished medicaid_ltss_countable_income
        # variable (e.g. via sim.apply_reform or constructor tbs+reform).
        pathway_income64 = np.where(
            (ci_override >= 0) & (not ci_abol_pw),
            np.asarray(ci_override, dtype=np.float32).astype(np.float64)
            + np.asarray(ci_override_res, dtype=np.float32).astype(np.float64),
            np.asarray(base_pw_inc, dtype=np.float64),
        )
        if not ci_abol_pw and direct_ci_pw:
            direct_ci = np.asarray(
                person("medicaid_ltss_countable_income", period), dtype=np.float32
            ).astype(np.float64) + np.asarray(ci_direct_res, dtype=np.float32).astype(
                np.float64
            )
            _ci_mk_h_pw = (
                person.get_holder("medicaid_ltss_countable_income_explicit_marker")
                if "medicaid_ltss_countable_income_explicit_marker"
                in person.simulation.tax_benefit_system.variables
                else None
            )
            _ci_mk_in_pw = _ci_mk_h_pw is not None and (
                period in set(_ci_mk_h_pw.get_input_periods(branch_name=branch_name))
            )
            if _ci_mk_in_pw:
                _ci_dir_mask_pw = np.asarray(
                    person("medicaid_ltss_countable_income_explicit_marker", period),
                    dtype=bool,
                )
            else:
                _ci_dir_mask_pw = (pathway_income64 == 0.0) & (direct_ci > 0.0)
            pathway_income64 = np.where(
                (ci_override < 0) & _ci_dir_mask_pw,
                direct_ci,
                pathway_income64,
            )
        special_limit64 = np.asarray(special_income_limit, dtype=np.float32).astype(
            np.float64
        )
        from policyengine_us.tools.ltss_mn_inputs import (
            compute_ltss_month_age,
            receives_ssi_for_period,
        )

        # Rhode Island 210-RICR-50-00-6 § 6.4(C)(2)-(3) restricts the EAD /
        # LTSS medically needy adult pathways to adults age 19+ (children under
        # age 19 are evaluated under MACC child pathways per 210-RICR-40-00-3).
        # Compute per-person SSA month-aware age so monthly_age, birth_year,
        # and birthday inputs never bleed across unrelated rows in a mixed batch.
        ltss_month_age, ltss_age_supplied = compute_ltss_month_age(
            person, period, branch_name=branch_name
        )
        # Michigan BEM 240 p. 4 (age attained within the calendar month),
        # Wisconsin MEH § 2.8.1 (institutional coverage begins upon a qualifying
        # admission after the birthday within the month), Kansas K.A.R.
        # 129-6-85(a) (age 65 attained within the eligibility month), and
        # Nebraska 477 NAC ch. 25 § 002.02 (eligible for one day of the month
        # -> eligible for the entire month) allow birthday-month elder (age 65)
        # qualification, whereas Rhode Island and North Carolina apply SSA's
        # 20 CFR § 416.120 first-of-month attainment rule.
        mi_wi_cal_age, _ = compute_ltss_month_age(
            person, period, branch_name=branch_name, calendar_month_attainment=True
        )
        b9_elder_age = where(
            (state == states.MI)
            | (state == states.WI)
            | (state == states.KS)
            | (state == states.NE)
            | (state == states.UT)
            | (state == states.ND)
            | (state == states.MN)
            | (state == states.HI),
            mi_wi_cal_age,
            ltss_month_age,
        )
        # Rhode Island 210-RICR-50-00-1 § 1.9(A)(1), 210-RICR-50-00-6
        # § 6.4(C)(2)(a), & 42 CFR § 435.120: confirmed § 1619(b) beneficiaries
        # (whose continuing SSI status is already confirmed) and active cash SSI
        # recipients (medicaid_ltss_ssi_income, receives_ssi, or explicit ssi
        # input unless ri_medicaid_ltss_ssi_requires_reevaluation is True) are
        # categorically SSI-eligible without requiring an annual ABD input.
        ri_sim_top = getattr(person, "simulation", None)
        ri_bn_top = getattr(ri_sim_top, "branch_name", "default")
        ri_ssi_h_top = (
            person.get_holder("ssi")
            if ri_sim_top is not None
            and "ssi" in ri_sim_top.tax_benefit_system.variables
            else None
        )
        ri_ssi_in_ps_top = (
            set(ri_ssi_h_top.get_input_periods(branch_name=ri_bn_top))
            & set(ri_ssi_h_top.get_known_periods(branch_name=ri_bn_top))
            if ri_ssi_h_top is not None
            else set()
        )
        ri_ssi_cash_top = np.zeros(person.count, dtype=bool)
        if period in ri_ssi_in_ps_top:
            ri_ssi_cash_top = ri_ssi_cash_top | (person("ssi", period) > 0)
        if period.this_year in ri_ssi_in_ps_top:
            ri_ssi_cash_top = ri_ssi_cash_top | (person("ssi", period.this_year) > 0)
        ri_ssi_reeval = np.asarray(
            person("ri_medicaid_ltss_ssi_requires_reevaluation", period), dtype=bool
        )
        ri_ssi_elig_top = (state == states.RI) & (
            person("medicaid_ltss_has_section_1619b_ssi_status", period)
            | (
                ~ri_ssi_reeval
                & (
                    (person("medicaid_ltss_ssi_income", period) > 0)
                    | receives_ssi_for_period(person, period, branch_name=ri_bn_top)
                    | ri_ssi_cash_top
                )
            )
        )
        # For MI (BEM 164 & BEM 240 p. 4), WI (MEH 27.5 & § 2.8.1), and RI
        # (210-RICR-50-00-6 § 6.4(C)), eligibility-month age drives elder (>= 65)
        # ABD status in BOTH directions, while non-explicit rows use per-person
        # medicaid_ltss_abd_explicit_marker and SGA-enforced is_ssi_disabled
        # (42 U.S.C. § 1382c) so another person's annual ABD override never
        # clobbers an unrelated disability row.
        abd_h_top = (
            person.get_holder("is_ssi_aged_blind_disabled")
            if ri_sim_top is not None
            and "is_ssi_aged_blind_disabled" in ri_sim_top.tax_benefit_system.variables
            else None
        )
        abd_marker_h = (
            person.get_holder("medicaid_ltss_abd_explicit_marker")
            if ri_sim_top is not None
            and "medicaid_ltss_abd_explicit_marker"
            in ri_sim_top.tax_benefit_system.variables
            else None
        )
        abd_marker_in = abd_marker_h is not None and (
            period.this_year
            in set(abd_marker_h.get_input_periods(branch_name=ri_bn_top))
        )
        abd_direct_input = abd_h_top is not None and (
            period.this_year in set(abd_h_top.get_input_periods(branch_name=ri_bn_top))
        )
        abd_row_explicit = (
            np.asarray(
                person("medicaid_ltss_abd_explicit_marker", period.this_year),
                dtype=bool,
            )
            if abd_marker_in
            else np.full(person.count, abd_direct_input, dtype=bool)
        )
        b9_state = (
            (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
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
        ssi_aged_thr_top = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        b9_monthly_elder_ok = ltss_age_supplied & (b9_elder_age >= ssi_aged_thr_top)
        b9_need_computed = (b9_state & ~abd_row_explicit) | (
            (state == states.MO) & (ltss_month_age < 18)
        )
        mn_smrt_certified = (state == states.MN) & np.asarray(
            person("mn_medicaid_ltss_has_ssa_or_smrt_disability_certification", period),
            dtype=bool,
        )
        if np.any(b9_need_computed):
            b9_elder_ok = where(
                ltss_age_supplied,
                b9_elder_age >= ssi_aged_thr_top,
                person("is_ssi_aged", period.this_year),
            )
            # 20 CFR §§ 416.974 & 416.976: evaluate non-blind SGA using monthly
            # LTSS earned income (when supplied or reformed) or already-gross
            # annual SSI earned income / 12, minus qualifying monthly IRWE,
            # unless is_ssi_disabled or ssi_engaged_in_sga is explicitly
            # supplied for the year.
            b9_is_blind_yr = np.asarray(
                person("is_blind", period.this_year), dtype=bool
            )
            b9_meets_dis = np.asarray(
                person("meets_ssi_disability_criteria", period.this_year), dtype=bool
            )
            ssi_dis_h = (
                person.get_holder("is_ssi_disabled")
                if ri_sim_top is not None
                and "is_ssi_disabled" in ri_sim_top.tax_benefit_system.variables
                else None
            )
            ssi_dis_m_h = (
                person.get_holder("medicaid_ltss_is_ssi_disabled_explicit_marker")
                if ri_sim_top is not None
                and "medicaid_ltss_is_ssi_disabled_explicit_marker"
                in ri_sim_top.tax_benefit_system.variables
                else None
            )
            ssi_dis_direct = ssi_dis_h is not None and (
                period.this_year
                in set(ssi_dis_h.get_input_periods(branch_name=ri_bn_top))
            )
            ssi_dis_m_in = ssi_dis_m_h is not None and (
                period.this_year
                in set(ssi_dis_m_h.get_input_periods(branch_name=ri_bn_top))
            )
            ssi_dis_row_explicit = (
                np.asarray(
                    person(
                        "medicaid_ltss_is_ssi_disabled_explicit_marker",
                        period.this_year,
                    ),
                    dtype=bool,
                )
                if ssi_dis_m_in
                else np.full(person.count, ssi_dis_direct, dtype=bool)
            )
            sga_h = (
                person.get_holder("ssi_engaged_in_sga")
                if ri_sim_top is not None
                and "ssi_engaged_in_sga" in ri_sim_top.tax_benefit_system.variables
                else None
            )
            sga_m_h = (
                person.get_holder("medicaid_ltss_ssi_engaged_in_sga_explicit_marker")
                if ri_sim_top is not None
                and "medicaid_ltss_ssi_engaged_in_sga_explicit_marker"
                in ri_sim_top.tax_benefit_system.variables
                else None
            )
            sga_direct = sga_h is not None and (
                period.this_year in set(sga_h.get_input_periods(branch_name=ri_bn_top))
            )
            sga_m_in = sga_m_h is not None and (
                period.this_year
                in set(sga_m_h.get_input_periods(branch_name=ri_bn_top))
            )
            sga_row_explicit = (
                np.asarray(
                    person(
                        "medicaid_ltss_ssi_engaged_in_sga_explicit_marker",
                        period.this_year,
                    ),
                    dtype=bool,
                )
                if sga_m_in
                else np.full(person.count, sga_direct, dtype=bool)
            )

            def _sga_recover_cents(vals):
                a32 = np.asarray(vals, dtype=np.float32)
                a64 = a32.astype(np.float64)
                r2 = np.round(a64, 2)
                h_ulp = 0.5 * np.spacing(np.abs(a32)).astype(np.float64)
                return np.where(
                    (h_ulp < 0.005) & (np.abs(a64 - r2) <= h_ulp * 1.01),
                    r2,
                    a64,
                )

            rep_e_raw32 = np.asarray(
                person("medicaid_ltss_reported_gross_earned_income", period),
                dtype=np.float32,
            )
            ge_ov_raw32 = np.asarray(
                person("medicaid_ltss_gross_earned_income_override", period),
                dtype=np.float32,
            )
            ge_h_sga = (
                person.get_holder("medicaid_ltss_gross_earned_income")
                if ri_sim_top is not None
                else None
            )
            ge_direct_sga = ge_h_sga is not None and (
                period in set(ge_h_sga.get_input_periods(branch_name=branch_name))
            )
            rep_e_res_sga = np.asarray(
                person(
                    "medicaid_ltss_reported_gross_earned_income_precision_residual",
                    period,
                ),
                dtype=np.float64,
            )
            ge_res_sga = np.asarray(
                person(
                    "medicaid_ltss_gross_earned_income_precision_residual",
                    period,
                ),
                dtype=np.float64,
            )

            def _exact_sga_amount(raw32_arr, res64_arr):
                raw64 = raw32_arr.astype(np.float64)
                return np.where(
                    res64_arr != 0.0,
                    raw64 + res64_arr,
                    _sga_recover_cents(raw32_arr),
                )

            rep_e_sga = np.where(
                rep_e_raw32 >= 0.0,
                _exact_sga_amount(rep_e_raw32, rep_e_res_sga),
                -1.0,
            )
            ge_ov_sga = np.where(
                ge_ov_raw32 >= 0.0,
                _exact_sga_amount(ge_ov_raw32, ge_res_sga),
                -1.0,
            )
            if ge_direct_sga:
                ge_dir_raw32 = np.asarray(
                    person("medicaid_ltss_gross_earned_income", period),
                    dtype=np.float32,
                )
                ge_mk_sga = np.asarray(
                    person("medicaid_ltss_gross_earned_income_explicit_marker", period),
                    dtype=bool,
                )
                ge_use_dir = (
                    ge_mk_sga
                    if np.any(ge_mk_sga)
                    else np.ones(person.count, dtype=bool)
                )
                ge_ov_sga = np.where(
                    (ge_ov_sga < 0.0) & ge_use_dir,
                    _exact_sga_amount(ge_dir_raw32, ge_res_sga),
                    ge_ov_sga,
                )
            from policyengine_us.tools.ltss_mn_inputs import (
                _is_reformed_in_tbs,
                compute_medicaid_ltss_gross_earned_effective64,
            )

            ge_reformed_sga = ri_sim_top is not None and _is_reformed_in_tbs(
                ri_sim_top.tax_benefit_system,
                "medicaid_ltss_gross_earned_income",
                period_obj=period,
            )
            if ge_reformed_sga:
                sga_mo_gross, _ = compute_medicaid_ltss_gross_earned_effective64(
                    person, period, parameters, branch_name=branch_name
                )
            else:
                direct_e_sga = np.where(ge_ov_sga >= 0.0, ge_ov_sga, rep_e_sga)
                if np.any(direct_e_sga < 0.0):
                    sga_sources = parameters(
                        period.this_year
                    ).gov.ssa.ssi.income.sources.earned
                    sga_tbs_vars = (
                        ri_sim_top.tax_benefit_system.variables
                        if ri_sim_top is not None
                        else {}
                    )
                    ann_ssi_e = np.zeros(person.count, dtype=np.float64)
                    for _src in sga_sources:
                        if _src in sga_tbs_vars:
                            ann_ssi_e = ann_ssi_e + _sga_recover_cents(
                                person(_src, period.this_year)
                            )
                        else:
                            _p_node = parameters(period.this_year)
                            for _part in str(_src).split("."):
                                _p_node = getattr(_p_node, _part)
                            ann_ssi_e = ann_ssi_e + float(_p_node)
                else:
                    ann_ssi_e = np.zeros(person.count, dtype=np.float64)
                sga_mo_gross = np.where(
                    direct_e_sga >= 0.0, direct_e_sga, ann_ssi_e / MONTHS_IN_YEAR
                )
            irwe_h_sga = (
                person.get_holder("medicaid_ltss_impairment_related_work_expenses")
                if ri_sim_top is not None
                else None
            )
            irwe_direct_sga = irwe_h_sga is not None and period in (
                set(irwe_h_sga.get_input_periods(branch_name=ri_bn_top))
                & set(irwe_h_sga.get_known_periods(branch_name=ri_bn_top))
            )
            irwe_reformed_sga = ri_sim_top is not None and _is_reformed_in_tbs(
                ri_sim_top.tax_benefit_system,
                "medicaid_ltss_impairment_related_work_expenses",
                period_obj=period,
            )
            if not irwe_direct_sga and not irwe_reformed_sga:
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_impairment_related_work_expenses import (
                    compute_medicaid_ltss_irwe_exact64,
                )

                sga_irwe = np.maximum(
                    compute_medicaid_ltss_irwe_exact64(person, period, parameters),
                    0.0,
                )
            else:
                sga_irwe = np.maximum(
                    _sga_recover_cents(
                        person("medicaid_ltss_impairment_related_work_expenses", period)
                    ),
                    0.0,
                )
            sga_countable = np.maximum(sga_mo_gross - sga_irwe, 0.0)
            sga_lim = float(parameters(period).gov.ssa.sga.non_blind)
            b9_engaged_in_sga = (
                np.round(sga_countable, 6) > np.round(sga_lim, 6)
            ) & ~b9_is_blind_yr
            # 42 CFR § 435.541(b)(1)(i), MI BEM 260 p. 2, WI MEH § 5.4.1,
            # NC MA-2525 p. 2, KDHE § 2662, MO DSS IM-70: active Title II
            # OASDI disability (SSDI) establishes Medicaid disability without
            # requiring a redundant raw meets_ssi_disability_criteria flag.
            b9_ssdi_disabled = (
                (state == states.RI)
                | (state == states.MI)
                | (state == states.WI)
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
            ) & ssdi_active_in_period(person, period)
            b9_computed_disabled = (
                b9_meets_dis & ~b9_engaged_in_sga
            ) | b9_ssdi_disabled
            b9_sga_override_disabled = (
                (
                    b9_meets_dis
                    & ~np.asarray(
                        person("ssi_engaged_in_sga", period.this_year), dtype=bool
                    )
                )
                | b9_ssdi_disabled
                if np.any(sga_row_explicit)
                else b9_computed_disabled
            )
            b9_ssi_disabled = np.where(
                ssi_dis_row_explicit,
                np.asarray(person("is_ssi_disabled", period.this_year), dtype=bool)
                if np.any(ssi_dis_row_explicit)
                else False,
                np.where(
                    sga_row_explicit,
                    b9_sga_override_disabled,
                    b9_computed_disabled,
                ),
            )
            dc_1619b_top = (state == states.DC) & np.asarray(
                person("medicaid_ltss_has_section_1619b_ssi_status", period), dtype=bool
            )
            # Approved Missouri State Plan § G (SPA MO-23-0030 p. 9/12):
            # blindness categorical eligibility applies only at age 18+, even
            # when an explicit federal is_ssi_aged_blind_disabled=True input is
            # supplied for a blind-only minor without independent disability.
            b9_blind_ok = where(
                state == states.MO,
                b9_is_blind_yr & (ltss_month_age >= 18),
                b9_is_blind_yr,
            )
            mo_under18_blind_only = (
                (state == states.MO)
                & b9_is_blind_yr
                & (ltss_month_age < 18)
                & (~b9_elder_ok)
                & (~b9_ssi_disabled)
            )
            b9_computed_abd = (
                b9_elder_ok
                | b9_blind_ok
                | b9_ssi_disabled
                | ri_ssi_elig_top
                | mn_smrt_certified
                | dc_1619b_top
            )
            b9_effective_abd = where(
                b9_state,
                where(
                    abd_row_explicit,
                    (aged_blind_disabled & (~mo_under18_blind_only))
                    | b9_monthly_elder_ok
                    | ri_ssi_elig_top
                    | mn_smrt_certified
                    | dc_1619b_top,
                    b9_computed_abd,
                ),
                aged_blind_disabled,
            )
        else:
            b9_effective_abd = where(
                b9_state,
                aged_blind_disabled
                | b9_monthly_elder_ok
                | ri_ssi_elig_top
                | mn_smrt_certified,
                aged_blind_disabled,
            )
        ri_unmodeled_minor = (state == states.RI) & (ltss_month_age < 19)
        # Louisiana LDH H-831.4, H-851.4 & I-1422/I-1423.2: unmarried minors
        # under age 18 who lived with an ineligible parent in the admission
        # month are subject to parental resource deeming beyond the parent's
        # $2,000 allowance. Per LDH H-851.4, ALL qualifying acute-care hospital
        # inpatients (expected to stay > 30 days) use only the minor's own
        # income and resources without admission-month parental deeming.
        la_unmodeled_entry_month_minor = np.zeros_like(aged_blind_disabled, dtype=bool)
        if np.any(state == states.LA):
            la_sim = getattr(person, "simulation", None)
            la_bn = getattr(la_sim, "branch_name", "default")
            la_vars = la_sim.tax_benefit_system.variables if la_sim is not None else {}
            la_by_in = (
                "birth_year" in la_vars
                and (la_bh := person.get_holder("birth_year")) is not None
                and bool(la_bh.get_input_periods(branch_name=la_bn))
            )
            la_ma_explicit = np.asarray(
                person("medicaid_ltss_monthly_age_explicit_marker", period),
                dtype=bool,
            )
            la_ann_age = person("age", period.this_year)
            la_eff_age = where(
                (monthly_age == 0) & (~la_ma_explicit) & (la_ann_age > 0),
                la_ann_age,
                monthly_age,
            )
            la_exact_18 = np.abs(la_eff_age - 18.0) <= 1e-6
            la_frac_18 = (la_eff_age > 18.0 + 1e-6) & (
                la_eff_age < 18.0 + (1.0 / 12.0) - 1e-6
            )
            la_minor_age = (
                (la_eff_age < 18)
                | (
                    la_exact_18
                    & (
                        (birth_month == 0)
                        | (birth_month > cur_month)
                        | ((birth_month == cur_month) & ~born_first_of_cur_month)
                    )
                )
                | (
                    la_frac_18
                    & (
                        (birth_month == 0)
                        | ((birth_month == cur_month) & ~born_first_of_cur_month)
                    )
                )
            )
            if la_by_in:
                la_by = person("birth_year", period.this_year)
                la_bm = birth_month
                if "birth_month" in la_vars:
                    la_bm_raw = person("birth_month", period.this_year)
                    la_bm = np.where(la_bm_raw > 0, la_bm_raw, la_bm)
                la_yr_age = period.start.year - la_by
                la_by_in_18 = la_yr_age == 18
                la_by_first = (la_bm == cur_month) & (birth_day == 1)
                la_by_minor = (la_yr_age < 18) | (
                    la_by_in_18
                    & (
                        (la_bm == 0)
                        | (la_bm > cur_month)
                        | ((la_bm == cur_month) & ~la_by_first)
                    )
                )
                la_minor_age = np.where(la_by > 0, la_by_minor, la_minor_age)
            la_hosp_minor_exempt = person("medicaid_ltss_is_hospital_inpatient", period)
            la_unmodeled_entry_month_minor = (
                (state == states.LA)
                & la_minor_age
                & ~la_hosp_minor_exempt
                & (person.marital_unit.nb_persons() == 1)
                & person("la_medicaid_ltss_is_month_of_separation_from_parents", period)
            )
        # Louisiana LAC 50:III.2313(B)(2)-(3), H-850, H-1041: acute hospital
        # inpatients cap at $2,982 SPECIAL_INCOME and full-month Medicare SNF
        # coinsurance cases cannot use projected care under LTC Spend-Down MNP.
        la_unmodeled_mn = (state == states.LA) & (
            person("medicaid_ltss_is_hospital_inpatient", period)
            | person("la_medicaid_ltss_medicare_snf_full_month_coinsurance", period)
        )
        # North Carolina (10A NCAC 23E .0202/.0203; MA-2270), Kansas (K.A.R.
        # 129-6-106(g)), and Nebraska (477 NAC ch. 25 § 002.03(B); 20 CFR
        # § 416.1202) apply entry/separation-month parental deeming for
        # unmarried minors under age 18 entering from a parental home -> fail
        # closed as UNMODELED during the admission/separation month.
        b11_unmodeled_entry_month_minor = np.zeros_like(aged_blind_disabled, dtype=bool)
        b11_states = (state == states.NC) | (state == states.KS) | (state == states.NE)
        if np.any(b11_states):
            # Use per-person compute_ltss_month_age (already computed into
            # ltss_month_age) so an unrelated row's 2025 birth_year never
            # overrides an NC/KS/NE applicant's explicit monthly_age=17.
            b11_exact_18 = np.abs(ltss_month_age - 18.0) <= 1e-6
            b11_frac_18 = (ltss_month_age > 18.0 + 1e-6) & (
                ltss_month_age < 18.0 + (1.0 / 12.0) - 1e-6
            )
            b11_minor_age = (
                (ltss_month_age < 18)
                | (
                    b11_exact_18
                    & (
                        (birth_month == 0)
                        | (birth_month > cur_month)
                        | ((birth_month == cur_month) & ~born_first_of_cur_month)
                    )
                )
                | (
                    b11_frac_18
                    & (
                        (birth_month == 0)
                        | ((birth_month == cur_month) & ~born_first_of_cur_month)
                    )
                )
            )
            b11_entry_flag = (
                (
                    (state == states.NC)
                    & person(
                        "nc_medicaid_ltss_is_month_of_separation_from_parents", period
                    )
                )
                | (
                    (state == states.KS)
                    & person("ks_medicaid_ltss_is_month_of_institutional_entry", period)
                )
                | (
                    (state == states.NE)
                    & person(
                        "ne_medicaid_ltss_is_month_of_separation_from_parents", period
                    )
                )
            )
            b11_unmodeled_entry_month_minor = (
                b11_states
                & b11_minor_age
                & (person.marital_unit.nb_persons() == 1)
                & b11_entry_flag
            )
        ma_non_abd_categorical = (state == states.MA) & (
            (ltss_month_age < 21)
            | (person("is_pregnant", period.this_year) & (ltss_month_age < 65))
        )
        # 130 CMR 520.002(B)(3): unmarried minors under age 18 in the month of
        # separation from the parental home remain subject to parental income
        # and asset deeming (modeled fail-closed UNMODELED only when explicitly
        # flagged as the separation month, never merely for sharing a facility
        # household with unrelated adults).
        ma_unmodeled_entry_month_minor = np.zeros_like(aged_blind_disabled, dtype=bool)
        if np.any(state == states.MA):
            ma_minor_lt18 = (
                (state == states.MA)
                & (ltss_month_age < 18)
                & (person.marital_unit.nb_persons() == 1)
            )
            ma_sep_flag = np.asarray(
                person("ma_medicaid_ltss_is_month_of_separation_from_parents", period),
                dtype=bool,
            )
            ma_unmodeled_entry_month_minor = ma_minor_lt18 & ma_sep_flag
        # MO DSS MHABD Manual § 0815.065.00: disabled minors under age 18
        # expected to stay <= 30 days in an NF or ICF/IID are treated as living
        # with their parents and subject to parental income and resource
        # deeming (§ 0805.020.15); fail closed as UNMODELED.
        mo_unmodeled_parental_deeming_minor = (
            (state == states.MO)
            & (ltss_month_age < 18)
            & (person.marital_unit.nb_persons() == 1)
            & np.asarray(
                person("mo_medicaid_ltss_minor_treated_as_living_with_parents", period),
                dtype=bool,
            )
        )
        mo_has_cs = person("medicaid_ltss_has_community_spouse", period)
        mo_both_institutional = (
            (person.marital_unit.nb_persons() == 2)
            & (person.marital_unit.sum(institutional) == 2)
            & (
                (state != states.MO)
                | person.marital_unit(
                    "mo_medicaid_ltss_spouses_share_same_room", period
                )
            )
        )
        ny_is_entry_temp_pw = (state == states.NY) & np.asarray(
            person("ny_medicaid_ltss_is_entry_or_temporary_stay", period), dtype=bool
        )
        medically_needy_modeled_setting = (
            (b9_effective_abd | ma_non_abd_categorical)
            & (
                (assistance_unit_size == 1)
                | (
                    (
                        (
                            (state == states.MO)
                            | (state == states.CT)
                            | (state == states.IL)
                            | (state == states.ME)
                            | (state == states.VT)
                            | (state == states.HI)
                        )
                        & (assistance_unit_size == 2)
                        & (~mo_has_cs)
                        & mo_both_institutional
                    )
                    | (
                        ((state == states.DC) | ny_is_entry_temp_pw)
                        & (assistance_unit_size == 2)
                        & (~mo_has_cs)
                    )
                )
            )
            & ~same_facility_unmodeled_couple
            & ~unmodeled_hospital_inpatient
            & ~ri_unmodeled_minor
            & ~la_unmodeled_entry_month_minor
            & ~b11_unmodeled_entry_month_minor
            & ~ma_unmodeled_entry_month_minor
            & ~mo_unmodeled_parental_deeming_minor
            & (
                ((state == states.WA) & (institutional | washington_hcbs))
                | (
                    (
                        (state == states.VA)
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
                    & institutional
                )
            )
        )
        # Rhode Island (210-RICR-50-00-2 § 2.5(B)(1) & 210-RICR-50-00-6
        # § 6.4(C)(3)): institutional medically needy requires SSI-method
        # countable income strictly above 300% of the SSI FBR ($2,982 in 2026),
        # whereas SPECIAL_INCOME applies the federal gross 300% ceiling under
        # 42 U.S.C. § 1396b(f)(4)(C). Applicants between $2,982 gross and
        # $2,982 SSI-method (e.g. $2,990 gross unearned -> $2,970 SSI-method)
        # fail closed as UNMODELED rather than entering RI's medically needy
        # pathway below its regulatory floor.
        ri_mn_below_floor = np.zeros_like(medically_needy_modeled_setting, dtype=bool)
        if np.any(
            medically_needy_modeled_setting
            & (state == states.RI)
            & (np.round(pathway_income64, 9) > np.round(special_limit64, 9))
        ):

            def _ri_recover_cents(values):
                arr32 = np.asarray(values, dtype=np.float32)
                arr64 = arr32.astype(np.float64)
                rounded = np.round(arr64, 2)
                half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
                return np.where(
                    (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                    rounded,
                    arr64,
                )

            def _ri_with_res64(values, residual):
                val64 = np.asarray(values, dtype=np.float32).astype(np.float64)
                res64 = np.asarray(residual, dtype=np.float32).astype(np.float64)
                return np.where(res64 != 0.0, val64 + res64, _ri_recover_cents(values))

            ssi_ex = parameters(period).gov.ssa.ssi.income.exclusions
            ri_gu_ov_on = (
                person("medicaid_ltss_gross_unearned_income_override", period) >= 0
            ) | person("medicaid_ltss_gross_unearned_income_explicit_marker", period)
            ri_ge_ov_on = (
                person("medicaid_ltss_gross_earned_income_override", period) >= 0
            ) | person("medicaid_ltss_gross_earned_income_explicit_marker", period)
            ri_rep_u_res = np.where(
                ri_gu_ov_on,
                person(
                    "medicaid_ltss_gross_unearned_income_precision_residual", period
                ),
                person(
                    "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                    period,
                ),
            )
            ri_rep_e_res = np.where(
                ri_ge_ov_on,
                person("medicaid_ltss_gross_earned_income_precision_residual", period),
                person(
                    "medicaid_ltss_reported_gross_earned_income_precision_residual",
                    period,
                ),
            )
            ri_unearned_gross = np.maximum(
                _ri_with_res64(
                    person("medicaid_ltss_qit_adjusted_unearned_income", period),
                    ri_rep_u_res,
                ),
                0.0,
            )
            ri_earned = np.maximum(
                _ri_with_res64(
                    person("medicaid_ltss_qit_adjusted_earned_income", period),
                    ri_rep_e_res,
                ),
                0.0,
            )
            ri_va_aa = _ri_recover_cents(
                max_(person("medicaid_ltss_va_aid_and_attendance_income", period), 0)
            )
            ri_fed_non_inc = _ri_recover_cents(
                max_(person("medicaid_ltss_excluded_non_income", period), 0)
            )
            ri_nb_aid = _ri_recover_cents(
                max_(
                    person("medicaid_ltss_state_local_needs_based_assistance", period),
                    0,
                )
            )
            ri_ltci = _ri_recover_cents(
                max_(
                    person("ri_medicaid_ltss_qualifying_ltci_distributions", period),
                    0,
                )
            )
            ri_reduced_va = _ri_recover_cents(
                max_(
                    person("ri_medicaid_ltss_reduced_va_pension", period),
                    0,
                )
            )

            # 20 CFR § 416.1124(c)(6) & (22), § 416.1112(c)(2), and SSA POMS
            # SI 00810.410 H.1 (incorporated via 210-RICR-50-00-2 § 2.5(B)(1)
            # & 210-RICR-40-00-3): exclude interest/dividends consistently
            # across monthly and annual representations, and exclude
            # non-overlapping infrequent/irregular unearned income up to the
            # quarterly SSI cap (never double-excluding income already excluded
            # under interest/dividends, VA A&A, federal non-income, qualifying
            # LTCI, or wholly state/local needs-based assistance).
            ri_infreq_u_cap = float(
                ssi_ex.infrequent_or_irregular.unearned_quarterly_cap
            )
            ri_infreq_e_cap = float(ssi_ex.infrequent_or_irregular.earned_quarterly_cap)

            def _ri_int_div_at(mp):
                raw_id = _ri_recover_cents(
                    max_(person("medicaid_ltss_interest_income", mp), 0)
                ) + _ri_recover_cents(
                    max_(person("medicaid_ltss_dividend_income", mp), 0)
                )
                countable_id = _ri_recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_countable_interest_and_dividend_income", mp
                        ),
                        0,
                    )
                )
                return np.maximum(raw_id - countable_id, 0.0)

            def _ri_non_int_other_unearned_excl_at(mp):
                return (
                    _ri_recover_cents(
                        max_(
                            person("medicaid_ltss_va_aid_and_attendance_income", mp), 0
                        )
                    )
                    + _ri_recover_cents(
                        max_(person("medicaid_ltss_excluded_non_income", mp), 0)
                    )
                    + _ri_recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_state_local_needs_based_assistance", mp
                            ),
                            0,
                        )
                    )
                    + _ri_recover_cents(
                        max_(
                            person(
                                "ri_medicaid_ltss_qualifying_ltci_distributions", mp
                            ),
                            0,
                        )
                    )
                    + _ri_recover_cents(
                        max_(
                            person("ri_medicaid_ltss_reduced_va_pension", mp),
                            0,
                        )
                    )
                )

            def _ri_net_infreq_u_at(mp, int_div_val, non_int_other_excl_val):
                raw_iu = _ri_recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_infrequent_or_irregular_unearned_income", mp
                        ),
                        0,
                    )
                )
                raw_ovl = _ri_recover_cents(
                    person(
                        "medicaid_ltss_infrequent_unearned_overlapping_interest_and_dividends",
                        mp,
                    )
                )
                int_ovl = np.where(
                    raw_ovl >= 0.0,
                    np.minimum(raw_ovl, int_div_val),
                    int_div_val,
                )
                raw_other_ovl = _ri_recover_cents(
                    person(
                        "medicaid_ltss_infrequent_unearned_overlapping_other_exclusions",
                        mp,
                    )
                )
                other_ovl = np.where(
                    raw_other_ovl >= 0.0,
                    np.minimum(raw_other_ovl, non_int_other_excl_val),
                    non_int_other_excl_val,
                )
                eff_ovl = np.minimum(raw_iu, int_ovl + other_ovl)
                return np.maximum(raw_iu - eff_ovl, 0.0)

            ri_int_div = _ri_int_div_at(period)
            ri_non_int_excl_cur = (
                ri_va_aa + ri_fed_non_inc + ri_nb_aid + ri_ltci + ri_reduced_va
            )
            q_start_m = ((period.start.month - 1) // 3) * 3 + 1
            ri_infreq_u_used = np.zeros_like(ri_unearned_gross, dtype=np.float64)
            ri_infreq_e_used = np.zeros_like(ri_earned, dtype=np.float64)
            for qm in range(q_start_m, period.start.month):
                qp = period.offset(qm - period.start.month, "month")
                qp_ex = parameters(qp).gov.ssa.ssi.income.exclusions
                qp_u_cap = float(qp_ex.infrequent_or_irregular.unearned_quarterly_cap)
                qp_e_cap = float(qp_ex.infrequent_or_irregular.earned_quarterly_cap)
                q_u = _ri_net_infreq_u_at(
                    qp, _ri_int_div_at(qp), _ri_non_int_other_unearned_excl_at(qp)
                )
                q_e = _ri_recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_infrequent_or_irregular_earned_income", qp
                        ),
                        0,
                    )
                )
                q_u_excl_m = np.minimum(
                    q_u, np.maximum(qp_u_cap - ri_infreq_u_used, 0.0)
                )
                q_e_excl_m = np.minimum(
                    q_e, np.maximum(qp_e_cap - ri_infreq_e_used, 0.0)
                )
                ri_infreq_u_used = ri_infreq_u_used + q_u_excl_m
                ri_infreq_e_used = ri_infreq_e_used + q_e_excl_m
            ri_infreq_u = np.minimum(
                _ri_net_infreq_u_at(period, ri_int_div, ri_non_int_excl_cur),
                np.maximum(ri_infreq_u_cap - ri_infreq_u_used, 0.0),
            )
            ri_infreq_e = np.minimum(
                _ri_recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_infrequent_or_irregular_earned_income",
                            period,
                        ),
                        0,
                    )
                ),
                np.maximum(ri_infreq_e_cap - ri_infreq_e_used, 0.0),
            )
            ri_unearned_base = np.maximum(
                ri_unearned_gross
                - ri_va_aa
                - ri_fed_non_inc
                - ri_ltci
                - ri_reduced_va
                - ri_int_div
                - ri_infreq_u,
                0.0,
            )
            ri_earned = np.maximum(ri_earned - ri_infreq_e, 0.0)
            ri_nb_aid_eff = np.minimum(ri_nb_aid, ri_unearned_base)
            ri_unearned = np.maximum(ri_unearned_base - ri_nb_aid_eff, 0.0)
            ri_nb_bar = _ri_recover_cents(
                max_(
                    person("medicaid_ltss_qit_adjusted_needs_based_income", period),
                    0,
                )
            )
            ri_nb_bar = np.maximum(ri_nb_bar - ri_nb_aid_eff, 0.0)
            ri_gen_excl = float(ssi_ex.general)
            ri_u_dis = np.minimum(np.maximum(ri_unearned - ri_nb_bar, 0.0), ri_gen_excl)
            ri_rem_gen = np.maximum(ri_gen_excl - ri_u_dis, 0.0)
            # 210-RICR-40-00-3 § 3.4.3(A)(6) & 20 CFR § 416.1112(c)(3): apply
            # the SSI student earned-income exclusion consecutively from
            # January up to the annual cap before $20/$65/IRWE/half/BWE.
            ri_stu_p = ssi_ex.blind_or_disabled_working_student
            ri_yr = period.this_year
            ri_reg_cur = np.asarray(
                person("medicaid_ltss_is_ssi_regularly_attending_student", period),
                dtype=bool,
            )
            ri_reg_exp = np.asarray(
                person(
                    "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker",
                    period,
                ),
                dtype=bool,
            )
            ri_ft_cur = np.asarray(person("is_full_time_student", ri_yr), dtype=bool)
            ri_stu_attending = np.where(ri_reg_exp, ri_reg_cur, ri_reg_cur | ri_ft_cur)
            ri_stu_bd = (
                person("is_blind", ri_yr)
                | person("meets_ssi_disability_criteria", ri_yr)
                | ((ltss_month_age < 65) & b9_effective_abd)
            )
            ri_stu_age_abd = (ltss_month_age < ri_stu_p.age_limit) & ri_stu_bd
            ri_is_student = (state == states.RI) & ri_stu_attending & ri_stu_age_abd
            ri_student_excl = np.zeros_like(ri_earned, dtype=np.float64)
            if np.any(ri_is_student):
                stu_mo = float(ri_stu_p.amount)
                stu_cap = float(ri_stu_p.cap)
                used_excl = np.zeros_like(ri_earned, dtype=np.float64)
                cur_m = period.start.month
                ri_sim_st = getattr(person, "simulation", None)
                ri_ssi_h_st = (
                    person.get_holder("ssi")
                    if ri_sim_st is not None
                    and "ssi" in ri_sim_st.tax_benefit_system.variables
                    else None
                )
                ri_ssi_in_ps = (
                    set(ri_ssi_h_st.get_input_periods(branch_name=branch_name))
                    & set(ri_ssi_h_st.get_known_periods(branch_name=branch_name))
                    if ri_ssi_h_st is not None
                    else set()
                )
                prev_q_e_used = np.zeros_like(ri_earned, dtype=np.float64)
                for prev_m in range(1, cur_m):
                    if (prev_m - 1) % 3 == 0:
                        prev_q_e_used = np.zeros_like(ri_earned, dtype=np.float64)
                    prev_p = period.offset(prev_m - cur_m, "month")
                    prev_in_scope = (
                        np.asarray(
                            person(
                                "medicaid_ltss_prior_month_student_exclusion_eligible",
                                prev_p,
                            ),
                            dtype=bool,
                        )
                        | (person("medicaid_ltss_ssi_income", prev_p) > 0)
                        | receives_ssi_for_period(
                            person, prev_p, branch_name=branch_name
                        )
                        | np.asarray(
                            person(
                                "medicaid_ltss_has_section_1619b_ssi_status", prev_p
                            ),
                            dtype=bool,
                        )
                    )
                    if prev_p in ri_ssi_in_ps:
                        prev_in_scope = prev_in_scope | (person("ssi", prev_p) > 0)
                    elif prev_p.this_year in ri_ssi_in_ps:
                        prev_in_scope = prev_in_scope | (
                            person("ssi", prev_p.this_year) > 0
                        )
                    prev_reg = np.asarray(
                        person(
                            "medicaid_ltss_is_ssi_regularly_attending_student", prev_p
                        ),
                        dtype=bool,
                    )
                    prev_reg_exp = np.asarray(
                        person(
                            "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker",
                            prev_p,
                        ),
                        dtype=bool,
                    )
                    prev_ft = np.asarray(
                        person("is_full_time_student", prev_p.this_year), dtype=bool
                    )
                    prev_attending = np.where(
                        prev_reg_exp, prev_reg, prev_reg | prev_ft
                    )
                    prev_age, _ = compute_ltss_month_age(
                        person, prev_p, branch_name=branch_name
                    )
                    prev_elig = (
                        (state == states.RI)
                        & prev_in_scope
                        & prev_attending
                        & ri_stu_bd
                        & (prev_age < ri_stu_p.age_limit)
                    )
                    # 20 CFR § 416.1112(c)(2)-(3): exclude qualifying
                    # infrequent/irregular earned income (up to $30/quarter)
                    # BEFORE computing prior-month student-cap usage.
                    prev_inf_e_raw = _ri_recover_cents(
                        max_(
                            person(
                                "medicaid_ltss_infrequent_or_irregular_earned_income",
                                prev_p,
                            ),
                            0,
                        )
                    )
                    prev_inf_e_cap = float(
                        parameters(
                            prev_p
                        ).gov.ssa.ssi.income.exclusions.infrequent_or_irregular.earned_quarterly_cap
                    )
                    prev_inf_e = np.minimum(
                        prev_inf_e_raw,
                        np.maximum(prev_inf_e_cap - prev_q_e_used, 0.0),
                    )
                    prev_q_e_used = prev_q_e_used + prev_inf_e
                    prev_e_gross = _ri_recover_cents(
                        max_(
                            person("medicaid_ltss_qit_adjusted_earned_income", prev_p),
                            0,
                        )
                    )
                    prev_e = np.where(
                        prev_elig,
                        np.maximum(prev_e_gross - prev_inf_e, 0.0),
                        0.0,
                    )
                    prev_ex = np.minimum(
                        np.minimum(stu_mo, prev_e),
                        np.maximum(stu_cap - used_excl, 0.0),
                    )
                    used_excl = used_excl + prev_ex
                cur_stu_ex = np.minimum(
                    np.minimum(stu_mo, ri_earned),
                    np.maximum(stu_cap - used_excl, 0.0),
                )
                ri_student_excl = np.where(ri_is_student, cur_stu_ex, 0.0)
            ri_earned_after_student = np.maximum(ri_earned - ri_student_excl, 0.0)
            ri_irwe = _ri_recover_cents(
                max_(
                    person(
                        "medicaid_ltss_excluded_impairment_related_work_expenses",
                        period,
                    ),
                    0,
                )
            )
            ri_aged_thr = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
            ri_bwe_elig = person("is_blind", ri_yr) & (
                (ltss_month_age < ri_aged_thr)
                | person("medicaid_ltss_received_blind_payments_before_age_65", period)
            )
            ri_bwe = np.where(
                ri_bwe_elig,
                _ri_recover_cents(
                    max_(person("medicaid_ltss_blind_work_expenses", period), 0)
                ),
                0.0,
            )
            ri_c_earned = np.maximum(
                np.maximum(
                    ri_earned_after_student
                    - ri_irwe
                    - ri_rem_gen
                    - float(ssi_ex.earned),
                    0.0,
                )
                * (1.0 - float(ssi_ex.earned_share))
                - ri_bwe,
                0.0,
            )
            ri_ssi_ci = ri_unearned - ri_u_dis + ri_c_earned
            ri_sim = getattr(person, "simulation", None)
            ri_bn = getattr(ri_sim, "branch_name", "default")
            ri_ci_inact = is_var_inactive(
                ri_sim, parameters, period, "medicaid_ltss_countable_income"
            )
            ri_ov_t = person("medicaid_ltss_countable_income_override", period)
            ri_ov_res_t = person(
                "medicaid_ltss_countable_income_override_precision_residual", period
            )
            ri_dir_res_t = person(
                "medicaid_ltss_countable_income_precision_residual", period
            )
            ri_has_ov = (ri_ov_t >= 0) & (not ri_ci_inact)
            ri_ov64 = _ri_with_res64(ri_ov_t, ri_ov_res_t)
            ri_countable_h = (
                person.get_holder("medicaid_ltss_countable_income")
                if ri_sim is not None
                else None
            )
            ri_ind_h = (
                person.get_holder("medicaid_ltss_individual_countable_income")
                if ri_sim is not None
                else None
            )
            ri_direct_holder_override = (
                ri_countable_h is not None
                and period
                in (
                    set(ri_countable_h.get_input_periods(branch_name=ri_bn))
                    & set(ri_countable_h.get_known_periods(branch_name=ri_bn))
                )
            ) or (
                ri_ind_h is not None
                and period
                in (
                    set(ri_ind_h.get_input_periods(branch_name=ri_bn))
                    & set(ri_ind_h.get_known_periods(branch_name=ri_bn))
                )
            )
            ri_no_gross = (ri_earned == 0.0) & (ri_unearned_gross == 0.0)
            ri_dir_row = np.zeros(person.count, dtype=bool)
            if ri_direct_holder_override:
                ri_ci_mk_h = (
                    person.get_holder("medicaid_ltss_countable_income_explicit_marker")
                    if ri_sim is not None
                    and "medicaid_ltss_countable_income_explicit_marker"
                    in ri_sim.tax_benefit_system.variables
                    else None
                )
                ri_ci_mk_in = ri_ci_mk_h is not None and period in set(
                    ri_ci_mk_h.get_input_periods(branch_name=ri_bn)
                )
                if ri_ci_mk_in:
                    ri_dir_row = np.asarray(
                        person(
                            "medicaid_ltss_countable_income_explicit_marker", period
                        ),
                        dtype=bool,
                    )
                    ri_dir_val64 = _ri_with_res64(
                        person("medicaid_ltss_countable_income", period), ri_dir_res_t
                    )
                    ri_ssi_ci = np.where(
                        ri_dir_row & (~ri_has_ov),
                        np.maximum(ri_dir_val64 - ri_gen_excl, 0.0),
                        ri_ssi_ci,
                    )
            ri_ssi_ci = np.where(
                ri_has_ov,
                np.maximum(ri_ov64 - ri_gen_excl, 0.0),
                np.where(
                    ri_no_gross & (~ri_dir_row),
                    np.maximum(pathway_income64 - ri_gen_excl, 0.0),
                    ri_ssi_ci,
                ),
            )
            ri_mn_below_floor = (state == states.RI) & (
                np.round(ri_ssi_ci, 6) <= np.round(special_limit64, 6)
            )
        # Rhode Island 210-RICR-50-00-6 § 6.4(C)(2)(a)-(c) & 210-RICR-50-00-1
        # § 1.9(A)(1) & SSA § 1619(b): SSI-eligible beneficiaries (cash SSI
        # recipients and confirmed § 1619(b) beneficiaries) are automatically
        # covered without the new-applicant $2,982 Special Income gross cap,
        # while non-SSI adults ages 19-64 require Medicare eligibility or
        # enrollment on the 300% Special Income pathway.
        ri_19_64_special_barred = np.zeros_like(
            medically_needy_modeled_setting, dtype=bool
        )
        ri_ssi_protected = (
            medically_needy_modeled_setting & (state == states.RI) & ri_ssi_elig_top
        )
        if np.any(medically_needy_modeled_setting & (state == states.RI)):
            ri_yr_sp = period.this_year
            ri_age_sp = ltss_month_age
            mc_h = (
                person.get_holder("is_medicare_eligible")
                if ri_sim_top is not None
                and "is_medicare_eligible" in ri_sim_top.tax_benefit_system.variables
                else None
            )
            mc_direct_in = mc_h is not None and (
                ri_yr_sp in set(mc_h.get_input_periods(branch_name=ri_bn_top))
            )
            mc_m_h = (
                person.get_holder("medicaid_ltss_is_medicare_eligible_explicit_marker")
                if ri_sim_top is not None
                and "medicaid_ltss_is_medicare_eligible_explicit_marker"
                in ri_sim_top.tax_benefit_system.variables
                else None
            )
            mc_m_in = mc_m_h is not None and (
                ri_yr_sp in set(mc_m_h.get_input_periods(branch_name=ri_bn_top))
            )
            mc_row_explicit = (
                np.asarray(
                    person(
                        "medicaid_ltss_is_medicare_eligible_explicit_marker", ri_yr_sp
                    ),
                    dtype=bool,
                )
                if mc_m_in
                else np.full(person.count, mc_direct_in, dtype=bool)
            )
            mc_enr_h = (
                person.get_holder("medicare_enrolled")
                if ri_sim_top is not None
                and "medicare_enrolled" in ri_sim_top.tax_benefit_system.variables
                else None
            )
            mc_enr_direct_in = mc_enr_h is not None and (
                ri_yr_sp in set(mc_enr_h.get_input_periods(branch_name=ri_bn_top))
            )
            mc_enr_m_h = (
                person.get_holder("medicaid_ltss_medicare_enrolled_explicit_marker")
                if ri_sim_top is not None
                and "medicaid_ltss_medicare_enrolled_explicit_marker"
                in ri_sim_top.tax_benefit_system.variables
                else None
            )
            mc_enr_m_in = mc_enr_m_h is not None and (
                ri_yr_sp in set(mc_enr_m_h.get_input_periods(branch_name=ri_bn_top))
            )
            mc_enr_row_explicit = (
                np.asarray(
                    person("medicaid_ltss_medicare_enrolled_explicit_marker", ri_yr_sp),
                    dtype=bool,
                )
                if mc_enr_m_in
                else np.full(person.count, mc_enr_direct_in, dtype=bool)
            )

            # 42 U.S.C. § 426 & RI 210-RICR-50-00-6 § 6.4(C)(2): when
            # eligibility-month age is < 65 (despite annual age 65 or another
            # person's annual Medicare override), do NOT let annual age 65
            # activate age-based Medicare eligibility or formula-derived
            # medicare_enrolled, and preserve the 24-month SSDI Medicare
            # disability pathway per person unless explicitly overridden.
            # Respect neutralized, abolished, or reformed is_medicare_eligible /
            # medicare_enrolled instead of bypassing active reforms.
            def _is_mc_var_reformed(v_name):
                _mc_sim = getattr(person, "simulation", None)
                if _mc_sim is None:
                    return False
                from policyengine_us.system import system as _b9_base_sys

                _cv = _mc_sim.tax_benefit_system.variables.get(v_name)
                _bv = _b9_base_sys.variables.get(v_name)
                if _cv is None or _bv is None:
                    return True
                if getattr(_cv, "is_neutralized", False) or getattr(
                    _cv, "is_deleted", False
                ):
                    return True
                _abol = getattr(
                    _mc_sim.tax_benefit_system.parameters.gov, "abolitions", None
                )
                if _abol is not None and v_name in getattr(_abol, "children", {}):
                    try:
                        if bool(getattr(_abol, v_name)(ri_yr_sp.start)):
                            return True
                    except Exception:
                        pass
                _cf = _cv.get_formula(ri_yr_sp)
                _bf = _bv.get_formula(ri_yr_sp)
                return (
                    getattr(_cv, "defined_for", None)
                    != getattr(_bv, "defined_for", None)
                    or getattr(_cv, "default_value", None)
                    != getattr(_bv, "default_value", None)
                    or (
                        _cf is not _bf
                        and (
                            _cf is None
                            or _bf is None
                            or getattr(_cf, "__code__", None)
                            != getattr(_bf, "__code__", None)
                        )
                    )
                )

            mc_elig_reformed = _is_mc_var_reformed("is_medicare_eligible")
            mc_enr_reformed = _is_mc_var_reformed("medicare_enrolled")
            mc_p = parameters(period).gov.hhs.medicare.eligibility
            mc_min_age = float(mc_p.min_age)
            # 42 CFR § 406.10(a)(1) & (b)(1): Medicare Part A entitlement begins
            # on the first day of the month in which an individual attains age
            # 65, EXCEPT when the 65th birthday falls on the 1st day of a month,
            # in which case entitlement begins on the 1st day of the preceding
            # month (including Dec. 1 of the prior year for a Jan. 1 birthday).
            from policyengine_us.tools.ltss_mn_inputs import compute_ltss_medicare_age

            ri_mc_age_sp = compute_ltss_medicare_age(
                person, period, ri_age_sp, branch_name=ri_bn_top
            )
            mc_gets_ssdi = person("social_security_disability", ri_yr_sp) > 0
            mc_months = person("months_receiving_social_security_disability", ri_yr_sp)
            mc_dis_elig = mc_gets_ssdi & (
                mc_months >= mc_p.min_months_receiving_social_security_disability
            )
            mc_status = person("immigration_status", ri_yr_sp)
            mc_statuses = mc_status.possible_values
            mc_allowed = np.isin(mc_status.decode_to_str(), mc_p.immigration_statuses)
            mc_lpr = (mc_status == mc_statuses.LEGAL_PERMANENT_RESIDENT) & (
                person("years_since_us_entry", ri_yr_sp)
                >= mc_p.permanent_resident_years
            )
            mc_part_a_q = (
                person("medicare_quarters_of_coverage", ri_yr_sp)
                >= parameters(
                    period
                ).gov.hhs.medicare.part_a.premium_free_quarters_threshold
            )
            mc_can_enroll_age = (
                (mc_status == mc_statuses.CITIZEN) | mc_lpr | (mc_allowed & mc_part_a_q)
            )
            ri_mc_dis_only = mc_dis_elig & mc_allowed
            ri_mc_monthly_elig = (
                (ri_mc_age_sp >= mc_min_age) & mc_can_enroll_age
            ) | ri_mc_dis_only
            ri_mc_elig = (
                person("is_medicare_eligible", ri_yr_sp)
                if mc_elig_reformed
                else where(
                    mc_row_explicit,
                    person("is_medicare_eligible", ri_yr_sp),
                    ri_mc_monthly_elig,
                )
            )
            ri_mc_enr = (
                person("medicare_enrolled", ri_yr_sp)
                if mc_enr_reformed
                else where(
                    mc_enr_row_explicit,
                    person("medicare_enrolled", ri_yr_sp),
                    person("medicare_enrolled", ri_yr_sp) & ri_mc_elig,
                )
            )
            ri_medicare_ok = (
                person(
                    "ri_medicaid_ltss_has_medicare_eligibility_or_enrollment", period
                )
                | ri_mc_elig
                | ri_mc_enr
            )
            ri_19_64_special_barred = (
                (state == states.RI)
                & (ri_age_sp >= 19)
                & (ri_age_sp < 65)
                & ~ri_ssi_elig_top
                & ~ri_medicare_ok
            )
        # Wisconsin Approved State Plan SPA WI-20-0016 (pp. 18 & 83: Medically
        # Needy Children under Age 18 using 150% FPL MAGI methodology with no
        # resource test) and WI-26-0010-A p. 9 / Attachment 2.2-A p. 54
        # (optional under-21 institutional medically needy group) are outside
        # this SSI-related ABD institutional LTSS screen. However, blind or
        # disabled under-21 applicants who satisfy the $2,000 ABD resource
        # limit (or spousal CSRA rules) independently qualify under Wisconsin's
        # approved ABD Medically Needy group (WI-25-0005 pp. 86-87, 42 CFR
        # § 435.324, which has no age-21 minimum) and enter
        # INSTITUTIONAL_MEDICALLY_NEEDY (or SPECIAL_INCOME if <= $2,982). Only
        # under-21 applicants exceeding the $2,000 ABD resource limit without a
        # community spouse fail closed as UNMODELED because the unmodeled
        # under-18/under-21 child MN groups apply non-ABD resource rules.
        wi_under21_unmodeled_mn = np.zeros_like(
            medically_needy_modeled_setting, dtype=bool
        )
        if np.any(medically_needy_modeled_setting & (state == states.WI)):
            wi_res_lim = float(
                parameters(period).gov.ssa.ssi.eligibility.resources.limit.individual
            )
            wi_res_cents = person("medicaid_ltss_countable_resources_cents", period)
            wi_own_res = np.where(
                wi_res_cents >= 0,
                np.asarray(wi_res_cents, dtype=np.float64) / 100.0,
                np.asarray(
                    person("medicaid_ltss_countable_resources", period),
                    dtype=np.float64,
                ),
            )
            wi_has_cs = person("medicaid_ltss_has_community_spouse", period)
            wi_under21 = (
                (state == states.WI)
                & medically_needy_modeled_setting
                & ltss_age_supplied
                & (ltss_month_age < 21)
            )
            wi_under21_unmodeled_mn = (
                wi_under21
                & ~wi_has_cs
                & (np.round(wi_own_res, 6) > np.round(wi_res_lim, 6))
            )
        # Maryland COMAR 10.09.24.10B(2)-(3): applicants whose income is at or
        # below 300% SSI ($2,982) but whose countable resources exceed Schedule
        # MA-2A ($2,000 individual; or CSRA + $2,000 at initial CS determination)
        # route automatically to INSTITUTIONAL_MEDICALLY_NEEDY (Schedule MA-2
        # $2,500 resource standard).
        md_exceeds_cn_res = np.zeros_like(medically_needy_modeled_setting, dtype=bool)
        if np.any(state == states.MD):

            def _md_recover_unique_cent(values):
                arr32 = np.asarray(values, dtype=np.float32)
                arr64 = arr32.astype(np.float64)
                rounded = np.round(arr64, 2)
                unique_cent = (
                    (rounded.astype(np.float32) == arr32)
                    & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
                    & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
                )
                return np.where(unique_cent, rounded, arr64)

            md_p = parameters(
                period
            ).gov.hhs.medicaid.eligibility.long_term_care.financial.md
            md_cn_lim = float(md_p.resources.categorically_needy_individual)
            md_res_f32 = np.asarray(
                person("medicaid_ltss_countable_resources", period), dtype=np.float32
            )
            md_res_cents = person("medicaid_ltss_countable_resources_cents", period)
            md_has_res_cents = md_res_cents >= 0
            md_sim = getattr(person, "simulation", None)
            md_branch = getattr(md_sim, "branch_name", "default")
            md_res_h = (
                person.get_holder("medicaid_ltss_countable_resources")
                if md_sim is not None
                else None
            )
            md_res_direct = (
                md_res_h is not None
                and period in md_res_h.get_input_periods(branch_name=md_branch)
            )

            def _is_md_res_reformed(v_name):
                if md_sim is None:
                    return False
                from policyengine_us.system import system as _md_r_base

                _mrv = md_sim.tax_benefit_system.variables.get(v_name)
                _mbrv = _md_r_base.variables.get(v_name)
                if _mrv is None or _mbrv is None:
                    return True
                _mrfn = _mrv.get_formula(period)
                _mbrfn = _mbrv.get_formula(period)
                return (
                    getattr(_mrv, "is_neutralized", False)
                    or getattr(_mrv, "is_deleted", False)
                    or getattr(_mrv, "adds", None) != getattr(_mbrv, "adds", None)
                    or getattr(_mrv, "subtracts", None)
                    != getattr(_mbrv, "subtracts", None)
                    or getattr(_mrv, "defined_for", None)
                    != getattr(_mbrv, "defined_for", None)
                    or getattr(_mrv, "default_value", None)
                    != getattr(_mbrv, "default_value", None)
                    or (
                        _mrfn is not _mbrfn
                        and (
                            _mrfn is None
                            or _mbrfn is None
                            or getattr(_mrfn, "__code__", None)
                            != getattr(_mbrfn, "__code__", None)
                        )
                    )
                )

            md_res_reformed = _is_md_res_reformed("medicaid_ltss_countable_resources")
            md_ind_res_reformed = _is_md_res_reformed(
                "medicaid_ltss_individual_countable_resources"
            )
            md_cs_res_reformed = _is_md_res_reformed(
                "medicaid_ltss_community_spouse_countable_resources"
            )
            md_res_direct_prec = np.asarray(
                person("medicaid_ltss_countable_resources_precision_residual", period),
                dtype=np.float32,
            )
            md_ind_res_f32 = np.asarray(
                person("medicaid_ltss_individual_countable_resources", period),
                dtype=np.float32,
            )
            md_raw_ind_res_prec = np.asarray(
                person(
                    "medicaid_ltss_individual_countable_resources_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            md_ind_res_prec = np.where(
                (not md_res_reformed)
                & (not md_ind_res_reformed)
                & (md_res_f32 == md_ind_res_f32),
                md_raw_ind_res_prec,
                np.float32(0.0),
            )
            md_res_prec = md_res_direct_prec if md_res_direct else md_ind_res_prec
            md_res_max_ulp = (
                float(np.spacing(np.max(np.abs(md_res_f32))))
                if md_res_f32.size
                else 0.0
            )
            md_res_lim = np.maximum(
                512.0 * np.spacing(np.abs(md_res_f32)).astype(np.float64),
                8.0 * md_res_max_ulp,
            )
            md_has_res_prec = (md_res_prec != 0.0) & (
                np.abs(md_res_prec.astype(np.float64)) <= md_res_lim
            )
            md_res64 = np.where(
                md_has_res_cents,
                md_res_cents.astype(np.float64) / 100.0,
                np.where(
                    md_has_res_prec,
                    md_res_f32.astype(np.float64) + md_res_prec.astype(np.float64),
                    _md_recover_unique_cent(md_res_f32),
                ),
            )
            md_has_cs = person("medicaid_ltss_has_community_spouse", period)
            md_is_init = person(
                "medicaid_ltss_is_initial_eligibility_determination", period
            )
            md_cs_res_f32 = np.asarray(
                person("medicaid_ltss_community_spouse_countable_resources", period),
                dtype=np.float32,
            )
            md_cs_res_cents = person(
                "medicaid_ltss_community_spouse_countable_resources_cents", period
            )
            md_has_cs_cents = md_cs_res_cents >= 0
            md_cs_h = (
                person.get_holder("medicaid_ltss_community_spouse_countable_resources")
                if md_sim is not None
                else None
            )
            md_cs_direct = md_cs_h is not None and period in md_cs_h.get_input_periods(
                branch_name=md_branch
            )
            md_cs_res_prec_direct = np.asarray(
                person(
                    "medicaid_ltss_community_spouse_countable_resources_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            md_ext_cs_prec = np.asarray(
                person(
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            md_rep_sp_mu = person.marital_unit.nb_persons() == 2
            md_mu_sp_prec = np.asarray(
                person.marital_unit.sum(md_raw_ind_res_prec) - md_raw_ind_res_prec,
                dtype=np.float32,
            )
            if md_cs_res_reformed:
                md_cs_res_prec = (
                    md_cs_res_prec_direct
                    if md_cs_direct
                    else np.zeros_like(md_cs_res_prec_direct, dtype=np.float32)
                )
            else:
                md_cs_res_prec = (
                    md_cs_res_prec_direct
                    if md_cs_direct
                    else np.where(
                        md_rep_sp_mu,
                        np.zeros_like(md_mu_sp_prec, dtype=np.float32)
                        if md_ind_res_reformed
                        else md_mu_sp_prec,
                        md_ext_cs_prec,
                    )
                )
            md_cs_max_ulp = (
                float(np.spacing(np.max(np.abs(md_cs_res_f32))))
                if md_cs_res_f32.size
                else 0.0
            )
            md_cs_lim = np.maximum(
                512.0 * np.spacing(np.abs(md_cs_res_f32)).astype(np.float64),
                8.0 * md_cs_max_ulp,
            )
            md_has_cs_prec = (md_cs_res_prec != 0.0) & (
                np.abs(md_cs_res_prec.astype(np.float64)) <= md_cs_lim
            )
            md_cs_res64 = np.where(
                md_has_cs_cents,
                md_cs_res_cents.astype(np.float64) / 100.0,
                np.where(
                    md_has_cs_prec,
                    md_cs_res_f32.astype(np.float64)
                    + md_cs_res_prec.astype(np.float64),
                    _md_recover_unique_cent(md_cs_res_f32),
                ),
            )
            md_res_r2 = np.round(md_res_f32.astype(np.float64), 2)
            md_cs_r2 = np.round(md_cs_res_f32.astype(np.float64), 2)
            md_res_unique = (
                (md_res_r2.astype(np.float32) == md_res_f32)
                & (np.round(md_res_r2 - 0.01, 2).astype(np.float32) != md_res_f32)
                & (np.round(md_res_r2 + 0.01, 2).astype(np.float32) != md_res_f32)
            )
            md_cs_unique = (
                (md_cs_r2.astype(np.float32) == md_cs_res_f32)
                & (np.round(md_cs_r2 - 0.01, 2).astype(np.float32) != md_cs_res_f32)
                & (np.round(md_cs_r2 + 0.01, 2).astype(np.float32) != md_cs_res_f32)
            )
            md_both_exact_init = (
                md_has_res_cents | md_has_res_prec | md_res_unique
            ) & (md_has_cs_cents | md_has_cs_prec | md_cs_unique)
            md_any_init_exact = (
                md_has_res_cents | md_has_res_prec | md_has_cs_cents | md_has_cs_prec
            )
            md_couple_res64 = np.where(
                md_both_exact_init,
                md_res64 + md_cs_res64,
                np.where(
                    md_any_init_exact,
                    np.round(
                        np.where(
                            md_has_res_cents | md_has_res_prec,
                            md_res64,
                            md_res_f32.astype(np.float64),
                        )
                        + np.where(
                            md_has_cs_cents | md_has_cs_prec,
                            md_cs_res64,
                            md_cs_res_f32.astype(np.float64),
                        ),
                        2,
                    ),
                    (md_res_f32 + md_cs_res_f32).astype(np.float64),
                ),
            )
            md_csra_f32 = np.asarray(
                person("medicaid_ltss_csra", period), dtype=np.float32
            )
            md_csra_res = np.asarray(
                person("medicaid_ltss_csra_precision_residual", period),
                dtype=np.float32,
            )
            md_snap_cents = person(
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
                period,
            )
            md_csra_h = person.get_holder("medicaid_ltss_csra")
            md_csra_sim = getattr(person, "simulation", None)
            md_direct_csra = (person("medicaid_ltss_csra_override", period) >= 0) | (
                md_csra_h is not None
                and md_csra_sim is not None
                and period
                in set(
                    md_csra_h.get_input_periods(
                        branch_name=getattr(md_csra_sim, "branch_name", "default")
                    )
                )
            )
            md_csra_reformed = False
            _md_csra_abol = False
            if md_csra_sim is not None:
                from policyengine_us.system import system as _md_base_sys

                _mcv = md_csra_sim.tax_benefit_system.variables.get(
                    "medicaid_ltss_csra"
                )
                _mbv = _md_base_sys.variables.get("medicaid_ltss_csra")
                if _mcv is None or _mbv is None:
                    md_csra_reformed = True
                else:
                    _mcfn = _mcv.get_formula(period)
                    _mbfn = _mbv.get_formula(period)
                    _md_csra_abol = is_var_inactive(
                        person, parameters, period, "medicaid_ltss_csra"
                    )
                    _mcv_end = getattr(_mcv, "end", None)
                    _mbv_end = getattr(_mbv, "end", None)
                    _md_csra_end_changed = _mcv_end != _mbv_end and (
                        _mcv_end is not None and str(_mcv_end) < str(period.start)
                    ) != (_mbv_end is not None and str(_mbv_end) < str(period.start))
                    md_csra_reformed = (
                        _md_csra_abol
                        or _md_csra_end_changed
                        or getattr(_mcv, "is_neutralized", False)
                        or getattr(_mcv, "is_deleted", False)
                        or getattr(_mcv, "default_value", None)
                        != getattr(_mbv, "default_value", None)
                        or getattr(_mcv, "adds", None) != getattr(_mbv, "adds", None)
                        or getattr(_mcv, "subtracts", None)
                        != getattr(_mbv, "subtracts", None)
                        or getattr(_mcv, "defined_for", None)
                        != getattr(_mbv, "defined_for", None)
                        or (
                            _mcfn is not _mbfn
                            and (
                                _mcfn is None
                                or _mbfn is None
                                or getattr(_mcfn, "__code__", None)
                                != getattr(_mbfn, "__code__", None)
                            )
                        )
                    )
            md_csra_half_ulp = 0.5 * np.spacing(np.abs(md_csra_f32)).astype(np.float64)
            md_csra_r2 = np.round(md_csra_f32.astype(np.float64), 2)
            md_csra_res_valid = (
                (not _md_csra_abol)
                & (md_csra_res != 0.0)
                & (
                    np.abs(md_csra_res.astype(np.float64))
                    <= 16.0 * np.spacing(np.abs(md_csra_f32)).astype(np.float64)
                )
            )
            md_csra_raw64 = (
                np.zeros_like(md_csra_f32, dtype=np.float64)
                if _md_csra_abol
                else np.where(
                    md_csra_res_valid,
                    md_csra_f32.astype(np.float64) + md_csra_res.astype(np.float64),
                    np.where(
                        (md_csra_half_ulp < 0.005)
                        & (
                            np.abs(md_csra_f32.astype(np.float64) - md_csra_r2)
                            <= md_csra_half_ulp * 1.01
                        ),
                        md_csra_r2,
                        md_csra_f32.astype(np.float64),
                    ),
                )
            )
            md_csra64 = np.where(
                (md_snap_cents >= 0) & (~md_direct_csra) & (not md_csra_reformed),
                np.minimum(
                    np.maximum(
                        (md_snap_cents.astype(np.float64) / 100.0)
                        * float(p.federal.csra.snapshot_share),
                        float(p.federal.csra.minimum),
                    ),
                    float(p.federal.csra.maximum),
                ),
                md_csra_raw64,
            )
            md_await_raw = np.asarray(
                person("medicaid_ltss_csra_resources_awaiting_transfer", period),
                dtype=np.float32,
            )
            md_await_cents = person(
                "medicaid_ltss_csra_resources_awaiting_transfer_cents", period
            )
            md_await_res = np.asarray(
                person(
                    "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual",
                    period,
                ),
                dtype=np.float32,
            )
            md_await_res_valid = (md_await_res != 0.0) & (
                np.abs(md_await_res.astype(np.float64))
                <= 16.0 * np.spacing(np.abs(md_await_raw)).astype(np.float64)
            )
            md_await64 = np.maximum(
                np.where(
                    md_await_cents >= 0,
                    md_await_cents.astype(np.float64) / 100.0,
                    np.where(
                        md_await_res_valid,
                        md_await_raw.astype(np.float64)
                        + md_await_res.astype(np.float64),
                        _md_recover_unique_cent(md_await_raw),
                    ),
                ),
                0.0,
            )
            md_cont_res64 = np.maximum(
                md_res64 - np.minimum(md_await64, md_csra64), 0.0
            )
            md_pre1989 = np.asarray(
                person(
                    "md_medicaid_ltss_first_institutionalized_before_oct_1989",
                    period,
                ),
                dtype=bool,
            )
            md_raw_refusal = np.asarray(
                person("medicaid_ltss_community_spouse_refusal_exception", period),
                dtype=bool,
            )
            if np.any((state == states.MD) & md_raw_refusal):
                sim_md_ref = getattr(person, "simulation", None)
                md_ref_has_period_input = False
                md_ref_has_formula = False
                if sim_md_ref is not None:
                    md_ref_var = sim_md_ref.tax_benefit_system.variables.get(
                        "medicaid_ltss_community_spouse_refusal_exception"
                    )
                    if md_ref_var is not None and (
                        md_ref_var.get_formula(period) is not None
                        or getattr(md_ref_var, "adds", None) is not None
                        or getattr(md_ref_var, "subtracts", None) is not None
                    ):
                        md_ref_has_formula = True
                    md_ref_h = person.get_holder(
                        "medicaid_ltss_community_spouse_refusal_exception"
                    )
                    if md_ref_h is not None:
                        md_b_name = getattr(sim_md_ref, "branch_name", "default")
                        md_ref_has_period_input = period in set(
                            md_ref_h.get_input_periods(branch_name=md_b_name)
                        )
                if not md_ref_has_formula and not md_ref_has_period_input:
                    md_raw_refusal = np.where(state == states.MD, False, md_raw_refusal)
            md_mcca_cs = md_has_cs & ~md_pre1989
            md_exceeds_cn_res = (state == states.MD) & np.where(
                md_mcca_cs,
                np.where(
                    md_is_init,
                    (np.round(md_couple_res64, 6) > np.round(md_csra64 + md_cn_lim, 6))
                    & ~(
                        md_raw_refusal
                        & (np.round(md_res64, 6) <= np.round(md_cn_lim, 6))
                    ),
                    np.round(md_cont_res64, 6) > np.round(md_cn_lim, 6),
                ),
                np.round(md_res64, 6) > np.round(md_cn_lim, 6),
            )
        # North Carolina (10A NCAC 23E .0203; MA-2252 & MA-2270), Nebraska
        # (477 NAC ch. 25 §§ 002-003; NE DHHS 477-000-012), Utah (Utah Admin.
        # Code R414-304-11(11)-(15); Manual § 463-1), Montana (ARM 37.82.1313,
        # .1320; ABD 013), and North Dakota (N.D. Admin. Code §§ 75-02-02.1-38.1,
        # -40, -41.1) have no 300% special income cap; all modeled institutional
        # applicants route directly to INSTITUTIONAL_MEDICALLY_NEEDY.
        # Hawaii Mandatory Categorically Needy (HAR § 17-1719-11.1(a)(1),
        # 42 C.F.R. § 435.121(e)(5), (f)) & Optional Categorically Needy
        # (100% HI FPL, HAR § 17-1719-11.1(a)(3), HAR §§ 17-1724.1-53,
        # -56(6)-(8), 42 U.S.C. §§ 1382a(b)(4)(A) & 1396a(r)(2)(A),
        # HI-19-0001 pp. 12, 20): aged >= 65 (in the eligibility month) or
        # disabled applicants whose whole-dollar floored net income is <= the
        # OCN standard ($1,500 Jan 1-12 / $1,530 eff. Jan 13, 2026 ind;
        # $2,027 / $2,075 couple, using the more advantageous of joint vs.
        # separate treatment for same-room couples), AND aged, blind, or
        # disabled individuals receiving or eligible for SSI/SSP (excluding
        # SSI/SSP cash per 42 C.F.R. § 435.121(f)) whose net income is <= the
        # SSI FBR — or whose net income exceeds the SSI FBR ($994 ind / $1,491
        # couple) but is met through a positive 42 C.F.R. § 435.121(e)(5), (f)
        # categorical spenddown via incurred care/medical expenses for SSI/SSP
        # beneficiaries and their eligible ABD spouses — qualify under
        # Categorically Needy (SPECIAL_INCOME); remaining over-standard or
        # non-SSI/SSP blind-only applicants route to INSTITUTIONAL_MEDICALLY_NEEDY.
        hi_ocn_qualifies_pw = np.zeros(person.count, dtype=bool)
        if np.any((state == states.HI) & institutional):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                compute_hi_ltss_net_and_ocn64,
            )

            _hi_pw_res = compute_hi_ltss_net_and_ocn64(person, period, parameters)
            hi_ocn_qualifies_pw = (
                (state == states.HI) & institutional & _hi_pw_res["hi_ocn_ok"]
            )
        # Vermont HBEE § 29.04(d)(4): group-of-2 couple budget is OPTIONAL
        # ("if it works to their advantage"); use coherent couple-level helper
        # so pathway, income, and resources agree without double-counting
        # aggregate medicaid_ltss_countable_income.
        vt_eff_pw_inc64 = pathway_income64
        vt_eff_sp_lim64 = special_limit64
        if np.any((state == states.VT) & institutional):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                compute_vt_couple_budgets64,
            )

            _vt_pw_b = compute_vt_couple_budgets64(
                person, period, parameters, include_mmmna=False
            )
            vt_eff_pw_inc64 = np.where(
                state == states.VT, _vt_pw_b["vt_eff_gross64"], pathway_income64
            )
            vt_eff_sp_lim64 = np.where(
                state == states.VT,
                _vt_pw_b["vt_eff_special_limit64"],
                special_limit64,
            )
        pathway_income64 = vt_eff_pw_inc64
        special_limit64 = vt_eff_sp_lim64
        # New Hampshire 6-month in-and-out continuation (offset > 0): carry
        # prior unearned and earned streams separately into `period` when a
        # peer in the same simulation populates only one stream at `period`,
        # so pathway routing stays coherent with the 6-month MN budget.
        if np.any((state == states.NH) & institutional):
            _nh_pw_6m = (
                (state == states.NH)
                & institutional
                & np.asarray(
                    person("nh_medicaid_ltss_elects_six_month_in_and_out", period),
                    dtype=bool,
                )
            )
            if np.any(_nh_pw_6m):
                _nh_pw_off = np.clip(
                    np.asarray(
                        person(
                            "nh_medicaid_ltss_in_and_out_budget_start_offset", period
                        ),
                        dtype=int,
                    ),
                    0,
                    5,
                )
                for _nh_ov in sorted({int(o) for o in _nh_pw_off[_nh_pw_6m] if o > 0}):
                    _nh_om = _nh_pw_6m & (_nh_pw_off == _nh_ov)
                    _nh_ws = period.offset(-_nh_ov, "month")
                    _lu = np.zeros(person.count, dtype=np.float64)
                    _hu = np.zeros(person.count, dtype=bool)
                    _hu_exp = np.zeros(person.count, dtype=bool)
                    _lu_is_agg = np.zeros(person.count, dtype=bool)
                    _le = np.zeros(person.count, dtype=np.float64)
                    _he = np.zeros(person.count, dtype=bool)
                    _he_exp = np.zeros(person.count, dtype=bool)
                    _nh_sim_pw = getattr(person, "simulation", None)
                    _nh_bn_pw = getattr(_nh_sim_pw, "branch_name", "default")

                    def _nh_pw_rec_cents(arr_in):
                        a32 = np.asarray(arr_in, dtype=np.float32)
                        a64 = a32.astype(np.float64)
                        r2 = np.round(a64, 2)
                        hulp = 0.5 * np.spacing(np.abs(a32)).astype(np.float64)
                        return np.where(
                            (hulp < 0.005) & (np.abs(a64 - r2) <= hulp * 1.01),
                            r2,
                            a64,
                        )

                    def _nh_pw_with_res(v_n, r_n, p_o):
                        raw_v = np.asarray(person(v_n, p_o), dtype=np.float32)
                        raw_r = np.asarray(person(r_n, p_o), dtype=np.float32)
                        return np.where(
                            raw_r != 0.0,
                            raw_v.astype(np.float64) + raw_r.astype(np.float64),
                            _nh_pw_rec_cents(raw_v),
                        )

                    for _k in range(_nh_ov + 1):
                        _kp = _nh_ws.offset(_k, "month")
                        _ru = np.asarray(
                            person("medicaid_ltss_reported_gross_unearned_income", _kp),
                            dtype=np.float64,
                        )
                        _re = np.asarray(
                            person("medicaid_ltss_reported_gross_earned_income", _kp),
                            dtype=np.float64,
                        )
                        _gu_ov = np.asarray(
                            person("medicaid_ltss_gross_unearned_income_override", _kp),
                            dtype=np.float64,
                        )
                        _ge_ov = np.asarray(
                            person("medicaid_ltss_gross_earned_income_override", _kp),
                            dtype=np.float64,
                        )
                        _gu = np.maximum(
                            _nh_pw_rec_cents(
                                person("medicaid_ltss_gross_unearned_income", _kp)
                            ),
                            0.0,
                        )
                        _ge = np.maximum(
                            _nh_pw_rec_cents(
                                person("medicaid_ltss_gross_earned_income", _kp)
                            ),
                            0.0,
                        )
                        if np.any(_gu_ov >= 0.0):
                            _gu_ov_64 = _nh_pw_with_res(
                                "medicaid_ltss_gross_unearned_income_override",
                                "medicaid_ltss_gross_unearned_income_override_precision_residual",
                                _kp,
                            )
                            _gu = np.where(
                                _gu_ov >= 0.0, np.maximum(_gu_ov_64, 0.0), _gu
                            )
                        elif np.any(_ru != -1.0):
                            _ru_64 = _nh_pw_with_res(
                                "medicaid_ltss_reported_gross_unearned_income",
                                "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                                _kp,
                            )
                            _gu = np.where(_ru != -1.0, np.maximum(_ru_64, 0.0), _gu)
                        if np.any(_ge_ov >= 0.0):
                            _ge_ov_64 = _nh_pw_with_res(
                                "medicaid_ltss_gross_earned_income_override",
                                "medicaid_ltss_gross_earned_income_override_precision_residual",
                                _kp,
                            )
                            _ge = np.where(
                                _ge_ov >= 0.0, np.maximum(_ge_ov_64, 0.0), _ge
                            )
                        elif np.any(_re != -1.0):
                            _re_64 = _nh_pw_with_res(
                                "medicaid_ltss_reported_gross_earned_income",
                                "medicaid_ltss_reported_gross_earned_income_precision_residual",
                                _kp,
                            )
                            _ge = np.where(_re != -1.0, np.maximum(_re_64, 0.0), _ge)
                        # Batch 15 R6 P1 #2: Track aggregate countable-income
                        # inputs and overrides at every month `_kp` in the
                        # 6-month window so an August $2,500 aggregate update
                        # carries forward into September instead of reverting
                        # to July's $8,000 when a peer reports September income.
                        _agg_k_has = np.zeros(person.count, dtype=bool)
                        _agg_k_val = np.zeros(person.count, dtype=np.float64)
                        _ind_ov_k = np.asarray(
                            person(
                                "medicaid_ltss_individual_countable_income_override",
                                _kp,
                            ),
                            dtype=np.float64,
                        )
                        _ci_ov_k = np.asarray(
                            person("medicaid_ltss_countable_income_override", _kp),
                            dtype=np.float64,
                        )
                        if _nh_sim_pw is not None:
                            for _v_agk, _r_agk, _mk_agk in (
                                (
                                    "medicaid_ltss_individual_countable_income",
                                    "medicaid_ltss_individual_countable_income_precision_residual",
                                    "medicaid_ltss_individual_countable_income_explicit_marker",
                                ),
                                (
                                    "medicaid_ltss_countable_income",
                                    "medicaid_ltss_countable_income_precision_residual",
                                    "medicaid_ltss_countable_income_explicit_marker",
                                ),
                            ):
                                _vh_agk = person.get_holder(_v_agk)
                                if (
                                    _vh_agk is not None
                                    and _kp
                                    in _vh_agk.get_input_periods(branch_name=_nh_bn_pw)
                                ):
                                    _mkak = np.asarray(person(_mk_agk, _kp), dtype=bool)
                                    _use_agk = (
                                        _mkak
                                        if np.any(_mkak)
                                        else np.ones(person.count, dtype=bool)
                                    )
                                    _v_agk_arr = np.maximum(
                                        _nh_pw_with_res(_v_agk, _r_agk, _kp),
                                        0.0,
                                    )
                                    _agg_k_val = np.where(
                                        _use_agk, _v_agk_arr, _agg_k_val
                                    )
                                    _agg_k_has = _agg_k_has | _use_agk
                        if np.any(_ind_ov_k >= 0.0):
                            _ind_ov_64 = _nh_pw_with_res(
                                "medicaid_ltss_individual_countable_income_override",
                                "medicaid_ltss_individual_countable_income_precision_residual",
                                _kp,
                            )
                            _agg_k_val = np.where(
                                _ind_ov_k >= 0.0,
                                np.maximum(_ind_ov_64, 0.0),
                                _agg_k_val,
                            )
                            _agg_k_has = _agg_k_has | (_ind_ov_k >= 0.0)
                        if np.any(_ci_ov_k >= 0.0):
                            _ci_ov_64 = _nh_pw_with_res(
                                "medicaid_ltss_countable_income_override",
                                "medicaid_ltss_countable_income_override_precision_residual",
                                _kp,
                            )
                            _agg_k_val = np.where(
                                _ci_ov_k >= 0.0,
                                np.maximum(_ci_ov_64, 0.0),
                                _agg_k_val,
                            )
                            _agg_k_has = _agg_k_has | (_ci_ov_k >= 0.0)
                        # Batch 15 R10 P1 #1: Distinguish explicit monthly
                        # reported/override streams from passive/annual
                        # fallbacks so an earlier explicit monthly wage or
                        # unearned report is never overwritten by the annual
                        # fallback when a peer updates the later month.
                        _ku_exp = (_ru != -1.0) | (_gu_ov >= 0.0)
                        _ke_exp = (_re != -1.0) | (_ge_ov >= 0.0)
                        _ku = _ku_exp | ((~_hu_exp) & (_gu > 0.0))
                        _ke = _ke_exp | ((~_he_exp) & (_ge > 0.0))
                        # Batch 15 R7/R8 P1 #2: When an aggregate override and
                        # explicit stream(s) coexist in the same month, split
                        # the aggregate across unearned and earned: if earned is
                        # explicit, keep min(_ge, agg) as earned; else if
                        # unearned is explicit, keep min(_gu, agg) as unearned
                        # and carry the residual (e.g. annual wages) as earned.
                        _agg_u = np.where(
                            _ke,
                            np.maximum(_agg_k_val - _ge, 0.0),
                            np.where(
                                _ku,
                                np.minimum(_gu, _agg_k_val),
                                _agg_k_val,
                            ),
                        )
                        _agg_e = np.where(
                            _ke,
                            np.minimum(_ge, _agg_k_val),
                            np.where(
                                _ku,
                                np.maximum(_agg_k_val - _gu, 0.0),
                                0.0,
                            ),
                        )
                        _lu = np.where(_agg_k_has, _agg_u, np.where(_ku, _gu, _lu))
                        _lu_is_agg = np.where(
                            _agg_k_has, True, np.where(_ku, False, _lu_is_agg)
                        )
                        _hu = _hu | _ku | _agg_k_has
                        _hu_exp = _hu_exp | _ku_exp | _agg_k_has
                        _le = np.where(_agg_k_has, _agg_e, np.where(_ke, _ge, _le))
                        _he = _he | _ke | _agg_k_has
                        _he_exp = _he_exp | _ke_exp | _agg_k_has
                    # Batch 15 R8/R10 P1 #2: Deduct federally excluded
                    # non-income receipts (Pub. L. 103-286, 38 U.S.C. § 5503(d))
                    # and VA Aid & Attendance in the projected month ONLY when
                    # carrying raw gross unearned income — never deduct a
                    # second time from a carried aggregate countable total.
                    _nh_cur_excl_u = _nh_pw_rec_cents(
                        max_(person("medicaid_ltss_excluded_non_income", period), 0)
                    ) + _nh_pw_rec_cents(
                        max_(
                            person(
                                "medicaid_ltss_va_aid_and_attendance_income", period
                            ),
                            0,
                        )
                    )
                    _nh_eff_u = np.where(
                        _hu,
                        np.maximum(
                            _lu - np.where(_lu_is_agg, 0.0, _nh_cur_excl_u), 0.0
                        ),
                        0.0,
                    )
                    _nh_eff_gross = _nh_eff_u + np.where(_he, _le, 0.0)
                    _nh_has_cur_agg = _agg_k_has
                    _nh_missing_cur = (~_nh_has_cur_agg) & (
                        ((~_ku_exp) & _hu) | ((~_ke_exp) & _he)
                    )
                    pathway_income64 = np.where(
                        _nh_om & _nh_missing_cur, _nh_eff_gross, pathway_income64
                    )
        pure_mn_only_state = (
            (state == states.NC)
            | (state == states.NE)
            | (state == states.UT)
            | (state == states.MT)
            | (state == states.ND)
            | (state == states.MA)
            | (state == states.MN)
            | (state == states.MO)
            | (state == states.IL)
            | ((state == states.HI) & (~hi_ocn_qualifies_pw))
            | (state == states.CA)
            | (state == states.NY)
        )
        # Maine Part 17 exclusions (me_medicaid_ltss_excluded_income and
        # single-month medicaid_ltss_state_local_needs_based_assistance) apply
        # BEFORE comparing non-excluded gross income against the 300% cap
        # (10-144 C.M.R. ch. 332 §§ 14-1, 14-5, 17-4).
        if np.any(state == states.ME):

            def _me_rec_cents(arr_in):
                a64 = np.asarray(arr_in, dtype=np.float64)
                r2 = np.round(a64, 2)
                return np.where(
                    r2.astype(np.float32) == np.asarray(arr_in, dtype=np.float32),
                    r2,
                    a64,
                )

            me_pw_excl = np.maximum(
                _me_rec_cents(person("me_medicaid_ltss_excluded_income", period)),
                0.0,
            )
            me_pw_sl_exp = np.asarray(
                person(
                    "medicaid_ltss_state_local_needs_based_assistance_explicit_marker",
                    period,
                ),
                dtype=bool,
            )
            me_pw_sim = getattr(person, "simulation", None)
            me_pw_sl_v = (
                me_pw_sim.tax_benefit_system.variables.get(
                    "medicaid_ltss_state_local_needs_based_assistance"
                )
                if me_pw_sim is not None
                else None
            )
            me_pw_sl_calc = me_pw_sl_v is not None and (
                bool(getattr(me_pw_sl_v, "adds", None))
                or bool(getattr(me_pw_sl_v, "subtracts", None))
                or me_pw_sl_v.get_formula(period) is not None
            )
            me_pw_sl_raw = np.maximum(
                _me_rec_cents(
                    person("medicaid_ltss_state_local_needs_based_assistance", period)
                ),
                0.0,
            )
            me_pw_sl = np.where(~me_pw_sl_exp & (not me_pw_sl_calc), 0.0, me_pw_sl_raw)
            pathway_income64 = np.where(
                state == states.ME,
                np.round(
                    np.maximum(
                        _me_rec_cents(pathway_income64) - me_pw_excl - me_pw_sl, 0.0
                    ),
                    6,
                ),
                pathway_income64,
            )
        # CT (DSS L01 § 2540.88 / Policy Transmittal 12-07 p. 6) and ME nursing
        # facilities (10-144 C.M.R. ch. 332 § 14-5.2.2) apply a strict < 300%
        # SSI cutoff, routing exact $2,982 equality to medically needy, whereas
        # ME acute hospitals (§ 14-1.1(I)(A)) apply an inclusive <= cutoff.
        # ME applies the $2,982 cap individually per CMS MACPro IG p. 3 and
        # Part 14 § 1. CT same-room spouses choose ONE coherent living-arrangement
        # budget (individual vs couple) across pathway, income, and resources,
        # comparing unit gross income against the single $2,982 cap (DSS P-5520.15).
        is_hosp_cur_pw = np.asarray(
            person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
        )
        strict_lt_cap_state = (state == states.CT) | (
            (state == states.ME) & ~is_hosp_cur_pw
        )
        ct_couple_au = (
            (state == states.CT)
            & (assistance_unit_size == 2)
            & (~mo_has_cs)
            & mo_both_institutional
        )
        ct_pw_choose_ind = np.zeros(person.count, dtype=bool)
        if np.any(ct_couple_au):
            from policyengine_us.tools.ltss_mn_inputs import (
                compute_ct_same_room_budgets64,
            )

            ct_pw_b = compute_ct_same_room_budgets64(person, period, parameters)
            ct_pw_choose_ind = ct_pw_b["ct_choose_ind"]
        me_couple_au = (
            (state == states.ME)
            & (assistance_unit_size == 2)
            & (~mo_has_cs)
            & mo_both_institutional
        )
        me_pw_choose_ind = np.zeros(person.count, dtype=bool)
        me_pw_cpl_gross = np.zeros(person.count, dtype=np.float64)
        if np.any(me_couple_au):
            from policyengine_us.tools.ltss_mn_inputs import (
                compute_me_same_room_budgets64,
            )

            me_pw_b = compute_me_same_room_budgets64(person, period, parameters)
            me_pw_choose_ind = me_pw_b["me_choose_ind"]
            me_pw_cpl_gross = me_pw_b["me_cpl_gross64"]
        dc_couple_au = (
            (state == states.DC)
            & (assistance_unit_size == 2)
            & (~mo_has_cs)
            & (person.marital_unit.nb_persons() == 2)
        )
        dc_pw_elect_comb = np.zeros(person.count, dtype=bool)
        dc_pw_cpl_ci = np.zeros(person.count, dtype=np.float64)
        if np.any(dc_couple_au):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                compute_dc_same_room_couple_election,
            )

            _, dc_pw_elect_comb, dc_pw_cpl_ci = compute_dc_same_room_couple_election(
                person, period, parameters
            )
        eff_pathway_income64 = np.where(
            ct_couple_au & ~ct_pw_choose_ind,
            person.marital_unit.sum(pathway_income64),
            np.where(
                me_couple_au & ~me_pw_choose_ind,
                me_pw_cpl_gross,
                np.where(
                    dc_couple_au & dc_pw_elect_comb,
                    dc_pw_cpl_ci,
                    pathway_income64,
                ),
            ),
        )
        eff_special_limit64 = special_limit64
        under_special_cap = np.where(
            strict_lt_cap_state,
            np.round(eff_pathway_income64, 9) < np.round(eff_special_limit64, 9),
            np.round(eff_pathway_income64, 9) <= np.round(eff_special_limit64, 9),
        )
        mn_special_income = (
            medically_needy_modeled_setting
            & ~ri_19_64_special_barred
            & ~wi_under21_unmodeled_mn
            & ~pure_mn_only_state
            & ~md_exceeds_cn_res
            & (ri_ssi_protected | hi_ocn_qualifies_pw | under_special_cap)
        )
        mn_medically_needy = (
            medically_needy_modeled_setting
            & ~ri_ssi_protected
            & ~hi_ocn_qualifies_pw
            & ~wi_under21_unmodeled_mn
            & ~la_unmodeled_mn
            & (pure_mn_only_state | (~under_special_cap) | md_exceeds_cn_res)
            & ~ri_mn_below_floor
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
