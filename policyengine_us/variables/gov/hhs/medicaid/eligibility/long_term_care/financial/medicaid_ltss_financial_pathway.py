from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)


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
    from policyengine_us.tools.ltss_mn_inputs import resolve_ssdi_monthly_amount64

    has_active_amt = resolve_ssdi_monthly_amount64(person, period, branch_name=bn) > 0.0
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
        "Arizona (CMS § 1115 ALTCS demonstration, approval letter PDF p. 23, "
        "expenditure authority 10), and "
        "Kentucky (42 U.S.C. §§ 1396a(a)(10)(A)(ii)(V) and 1396d(a); SPA "
        "KY-25-0001 p. 69), modeled routes are SSI-related, so a person who is "
        "not aged, blind, or disabled is unmodeled (42 CFR 435.236; 42 CFR "
        "435.1005); Ohio's "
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
        "(hospital inpatient stays fail closed), post-admission Georgia "
        "same-facility couples (§ 2510) are evaluated individually first "
        "and fail closed only when at least one spouse reaches or exceeds "
        "the 300% special income limit while flagged via "
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility, "
        "and Georgia admission-month dual-institutional couples (§§ 2502, "
        "2503, and 2510, where a $3,000 combined couple resource limit "
        "applies in both same-facility and separate-facility placements "
        "during the admission month) fail closed when flagged via "
        "ga_medicaid_ltss_is_month_of_admission or "
        "medicaid_ltss_is_month_of_institutional_admission (both reset each "
        "month). "
        "Idaho restricts the 300% long-term care pathway to nursing "
        "facilities and ICF/IIDs, so active hospital-only inpatient stays "
        "fail closed (IDAPA 16.03.05.720); under federal 42 CFR 435.622(c) "
        "and CMS MACPro IG p. 2 (overriding IDAPA 16.03.05.735.03; see "
        "us-id:medicaid-ltss-hospital-to-nf-30-day-period), continuous "
        "hospital days immediately preceding a nursing-facility transfer "
        "count toward the 30-day stay, so callers who have transitioned to "
        "a nursing facility leave medicaid_ltss_is_hospital_inpatient "
        "false; Idaho's PAARR disability "
        "deeming for skilled-nursing residents (§ 720.05) and 6-month "
        "same-room couple election (§ 720.01) are unmodeled (assistance "
        "unit size 2 fails closed). Arizona qualifying ALTCS institutional "
        "residents under A.R.S. § 36-2934(A)(4), A.A.C. R9-28-406(A)(1) "
        "(NF, age-limited IMD under 21, age 21 for individuals who were "
        "receiving qualifying inpatient psychiatric services immediately before "
        "turning 21 and continue to require them — ending when those services "
        "are no longer required or at age 22, whichever is earlier, under "
        "42 U.S.C. § 1396d(h)(1)(C), requiring BOTH "
        "medicaid_ltss_is_temporary_hospitalization_from_imd=True and "
        "az_medicaid_ltss_imd_continuing_from_before_age_21=True during "
        "temporary acute hospitalization — or age 65+, ICF/IID, qualifying "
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
        "exceptions are caller-resolved; acute-care-only Institutional "
        "Medicaid Hospital—when medicaid_ltss_is_hospital_inpatient=True and "
        "both medicaid_ltss_is_temporary_hospitalization_from_nursing_facility "
        "and medicaid_ltss_is_temporary_hospitalization_from_icf_iid are "
        "False—provides no LTSS so it disallows QITs and is exempt from the "
        "42 USC 1396p(f) home-equity bar, whereas temporary hospitalizations "
        "from a nursing facility or ICF/IID retain QIT eligibility and the "
        "home-equity bar), New Mexico "
        "aged, blind, or disabled Institutional Care Medicaid residents "
        "under N.M. Admin. Code §§ 8.281.400.10, 8.281.500.17, and "
        "8.281.500.18 (nursing facility, ICF/IID, and acute-care hospital "
        ">= 30 days, with acute-care-only hospital inpatients exempt from the "
        "42 USC 1396p(f)(1)(A) LTSS home-equity bar only when "
        "medicaid_ltss_is_hospital_inpatient=True and both "
        "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility and "
        "medicaid_ltss_is_temporary_hospitalization_from_icf_iid are False; "
        "temporary hospitalizations from a nursing facility under 8.312.2.16 "
        "NMAC or an ICF/IID under 8.313.2.20 NMAC remain subject to the "
        "$752,000 home-equity bar; lower 100% "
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
        "(OAC 317:35-19-21 and 317:35-9-65; acute hospital stays and "
        "separation-month minors < 18 [initial or continuing] under OAC "
        "317:35-9-65 / 317:35-7-36 fail closed), Kentucky Medicaid-category "
        "(42 U.S.C. § 1396d(a) [SSA § 1905(a)]: aged, blind, or disabled; "
        "under age 21; pregnant; or parent/caretaker relative per "
        "42 U.S.C. § 1396a(a)(10)(A)(ii)(V) and CMS-approved SPA KY-25-0001 "
        "pp. 68-69; adults aged 21-64 outside those statutory categories fail "
        "closed) NF and acute-care "
        "hospital >= 30-day residents (907 KAR 20:005 § 1(3)(c)1; ICF/IID via "
        "ky_medicaid_ltss_is_icf_iid—where § 1(3)(c)3 compares income against "
        "cost of care when gross income exceeds 300% of SSI, so all flagged "
        "ICF/IID applicants conservatively fail closed—separation-month "
        "married non-community-spouse applicants, post-separation "
        "same-facility ABD couples jointly applying for or receiving "
        "institutional Medicaid and sharing a room via "
        "ky_medicaid_ltss_spouses_share_same_room and "
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility "
        "per MS 3540 p. 273 [continuing same-facility spouses in separate "
        "rooms, single-applicant shared-room stays, and ABD+MAGI mixed couples "
        "use individual SPECIAL_INCOME budgeting], and "
        "separation-month minors < 18 fail closed), and Arkansas aged, blind, "
        "or disabled NF/ICF-IID residents (AR MS H-111 / E-502; acute "
        "hospital stays and entry-month dual-institutional couples flagged "
        "via ar_medicaid_ltss_is_month_of_institutional_entry fail closed), "
        "Iowa aged, blind, or disabled NF residents aged 21+ (441 IAC "
        "75.6(4)(b) and Iowa Code § 633C.3; under-21, ICF/IID, specialized "
        "NF care, same-room couples, and entry/separation-month "
        "dual-institutional couples in same or different facilities fail "
        "closed under 441 IAC 75.82(4)(d) — ruling over Iowa HHS Employees' "
        "Manual Title 8 Ch. I p. 17 per "
        "us-ia:medicaid-ltss-entry-month-different-facility-couple — while "
        "post-entry spouses in separate rooms or different facilities and "
        "spouses explicitly separated in a prior month under IA-25-0031 "
        "§ C.1.a and 42 CFR § 435.602 budget individually), Nevada aged, "
        "blind, or disabled NF, ICF/IID, and qualifying 30-day acute-care "
        "hospital residents (NV MAM F-100, F-110.1, and E-245.2.1; entry-month "
        "unmarried minors through their 18th-birthday attainment month fail "
        "closed), and South Carolina aged, blind, or disabled NF, ICF/IID, "
        "and qualifying hospital >= 30-day residents (S.C. Code Regs. "
        "126-365(H) and "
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
        "closed), Michigan, Wisconsin, and Rhode Island aged, blind, or "
        "disabled institutional residents, Louisiana aged, blind, or disabled "
        "NF/ICF-IID and qualifying acute-hospital residents (La. Admin. Code "
        "tit. 50, pt. III § 2313; LDH H-831.4, H-850, H-851.4, H-1041; "
        "hybrid 300% special income cap and LTC Spend-Down MNP; entry-month "
        "unmarried minors under 18 with parental deeming fail closed), West "
        "Virginia aged, blind, or disabled NF/ICF-IID and qualifying "
        "acute-hospital residents (W. Va. IMM §§ 24.7.2, 24.8; SPA WV-25-0003; "
        "hybrid 300% special income cap and monthly medically needy spenddown "
        "with $200 MNIL), and Maryland aged, blind, or disabled institutional "
        "residents (COMAR 10.09.24.07, .10, .10-1; SPA MD-16-0003; hybrid "
        "300% categorically needy route and medically needy available-income "
        "route under COMAR 10.09.24.10D(6), distinct from the separate "
        ".10D(8) 6-month spend-down, with Maryland's .10D(6) available-income "
        "test applying to both institutional routes) route to SPECIAL_INCOME (or INSTITUTIONAL_MEDICALLY_NEEDY "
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
        "Aged, blind, or disabled status uses annual inputs as a baseline, "
        "while MI, WI, RI, LA, WV, and MD also evaluate monthly age "
        "attainment (turning 65 within the calendar month in MI/WI or under "
        "SSA's day-before rule in RI/LA/WV/MD, plus LA's admission-month "
        "minor deeming age-18 check), monthly SGA/IRWE, and monthly SSI "
        "status on this screen. The setting input is "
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
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-1.pdf#page=3",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/005/",
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/040/",
        "https://www.medicaid.gov/medicaid/spa/downloads/KY-25-0001.pdf#page=69",
        "https://www.ssa.gov/OP_Home/ssact/title19/1902.htm",
        "https://www.ssa.gov/OP_Home/ssact/title19/1905.htm",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=273",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=168",
        "https://humanservices.arkansas.gov/rules/medical-services-policy-manual/",
        "https://www.legis.iowa.gov/docs/iac/chapter/09-02-2026.441.75.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/B-300_MAABD_MEDICAL_CATEGORIES_Mar_17.pdf#page=12",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/mam/f-100-long-term-care-services-ada-8.2025.pdf",
        "https://msp.scdhhs.gov/mppm/",
        "https://www.medicaid.gov/medicaid/spa/downloads/SC-25-0011.pdf#page=10",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-A/section-416.120",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        from policyengine_us.tools.ltss_mn_inputs import (
            ltss_is_hospital_inpatient_at,
            ltss_setting_at,
        )

        state = person.household("state_code", period)
        states = state.possible_values
        setting = ltss_setting_at(person, period)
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
        # 42 U.S.C. § 1396d(a)(iii) & 42 CFR § 435.236: honor explicit
        # monthly_age at the age-65 threshold in OK, KY, and AR when monthly_age
        # differs from annual age (e.g. annual age 64 with October monthly_age
        # 65 qualifies; annual age 65 with March monthly_age 64 does not qualify
        # as aged unless otherwise blind/disabled or explicitly marked ABD).
        b6_age_state = (
            (state == states.OK) | (state == states.KY) | (state == states.AR)
        )
        if np.any(b6_age_state):
            b6_ma = np.asarray(person("monthly_age", period), dtype=np.float64)
            b6_ann_age = np.asarray(person("age", period.this_year), dtype=np.float64)
            b6_ma_diff = b6_age_state & (b6_ma > 0) & (b6_ma != b6_ann_age)
            if np.any(b6_ma_diff):
                b6_abd_arr = np.asarray(aged_blind_disabled, dtype=bool)
                b6_abd_exp = np.zeros(person.count, dtype=bool)
                b6_sim = getattr(person, "simulation", None)
                if b6_sim is not None:
                    b6_bn = getattr(b6_sim, "branch_name", "default")
                    b6_abd_h = person.get_holder("is_ssi_aged_blind_disabled")
                    if b6_abd_h is not None and period.this_year in set(
                        b6_abd_h.get_input_periods(branch_name=b6_bn)
                    ):
                        from policyengine_core import periods as pe_periods

                        b6_sit = getattr(b6_sim, "situation_input", None) or getattr(
                            b6_sim, "_ltss_builder_input", None
                        )
                        if b6_sit is None:
                            _b6_anc_sit = getattr(b6_sim, "parent_branch", None)
                            while _b6_anc_sit is not None and b6_sit is None:
                                b6_sit = getattr(
                                    _b6_anc_sit, "situation_input", None
                                ) or getattr(_b6_anc_sit, "_ltss_builder_input", None)
                                _b6_anc_sit = getattr(
                                    _b6_anc_sit, "parent_branch", None
                                )
                        b6_ppl = (
                            b6_sit.get("people", {}) if isinstance(b6_sit, dict) else {}
                        )
                        b6_raw_def = getattr(
                            b6_sim, "default_input_period", None
                        ) or getattr(b6_sim, "_ltss_builder_default_period", None)
                        b6_def_p = None
                        if b6_raw_def is not None:
                            try:
                                b6_def_p = pe_periods.period(str(b6_raw_def))
                            except Exception:
                                b6_def_p = None
                        b6_axes = (
                            b6_sit.get("axes") if isinstance(b6_sit, dict) else None
                        )
                        b6_pids = list(getattr(person, "ids", ()))
                        b6_rec = getattr(b6_abd_h, "_ltss_set_inputs", None)
                        b6_anc_bns = {b6_bn, "default"}
                        _b6_cur_s = b6_sim
                        while _b6_cur_s is not None:
                            b6_anc_bns.add(getattr(_b6_cur_s, "branch_name", "default"))
                            _b6_cur_s = getattr(_b6_cur_s, "parent_branch", None)
                        b6_has_rt = isinstance(b6_rec, (set, frozenset)) and any(
                            bn_r in b6_anc_bns
                            and (
                                p_r == period.this_year
                                or p_r.contains(period.this_year)
                            )
                            for bn_r, p_r in b6_rec
                        )
                        b6_bkeys = (
                            list(b6_ppl.keys()) if isinstance(b6_ppl, dict) else []
                        )
                        b6_nb = len(b6_bkeys)
                        b6_is_ax = (
                            b6_nb > 0
                            and len(b6_pids) == person.count
                            and person.count >= b6_nb
                            and person.count % b6_nb == 0
                            and all(
                                b6_pids[i] == f"{b6_bkeys[i % b6_nb]}{i // b6_nb}"
                                for i in range(person.count)
                            )
                        )
                        b6_can_map = (
                            len(b6_pids) == person.count
                            and b6_ppl
                            and (b6_is_ax or all(pid in b6_ppl for pid in b6_pids))
                        )
                        if b6_has_rt or not b6_can_map:
                            b6_abd_exp[:] = True
                        else:
                            for i_b6, pid_b6 in enumerate(b6_pids):
                                opid_b6 = b6_bkeys[i_b6 % b6_nb] if b6_is_ax else pid_b6
                                pd_b6 = b6_ppl.get(opid_b6)
                                if not isinstance(pd_b6, dict):
                                    continue
                                v_b6 = pd_b6.get("is_ssi_aged_blind_disabled")
                                if v_b6 is None:
                                    continue
                                if isinstance(v_b6, dict):
                                    for k_b6, kv_b6 in v_b6.items():
                                        if kv_b6 is None:
                                            continue
                                        try:
                                            pk_b6 = pe_periods.period(str(k_b6))
                                        except Exception:
                                            continue
                                        if pk_b6 == period.this_year or pk_b6.contains(
                                            period.this_year
                                        ):
                                            b6_abd_exp[i_b6] = True
                                            break
                                elif b6_def_p is not None and (
                                    b6_def_p == period.this_year
                                    or b6_def_p.contains(period.this_year)
                                ):
                                    b6_abd_exp[i_b6] = True
                            if isinstance(b6_axes, list) and b6_nb > 0:
                                for dim_b6 in b6_axes:
                                    if not isinstance(dim_b6, list):
                                        continue
                                    for ax_b6 in dim_b6:
                                        if (
                                            isinstance(ax_b6, dict)
                                            and ax_b6.get("name")
                                            == "is_ssi_aged_blind_disabled"
                                        ):
                                            ax_p_raw = ax_b6.get("period") or b6_raw_def
                                            try:
                                                ax_p_b6 = (
                                                    pe_periods.period(str(ax_p_raw))
                                                    if ax_p_raw is not None
                                                    else None
                                                )
                                            except Exception:
                                                ax_p_b6 = None
                                            if ax_p_b6 is None or (
                                                ax_p_b6 == period.this_year
                                                or ax_p_b6.contains(period.this_year)
                                                or period.this_year.contains(ax_p_b6)
                                            ):
                                                ai_b6 = int(ax_b6.get("index", 0))
                                                if 0 <= ai_b6 < b6_nb:
                                                    b6_abd_exp[ai_b6::b6_nb] = True
                b6_turned_65 = (
                    b6_ma_diff
                    & (b6_ma >= 65)
                    & (b6_ann_age < 65)
                    & (~(b6_abd_exp & (~b6_abd_arr)))
                )
                b6_not_yet_65 = (
                    b6_ma_diff
                    & (b6_ma < 65)
                    & (b6_ann_age >= 65)
                    & (~(b6_abd_exp & b6_abd_arr))
                    & (~np.asarray(person("is_blind", period.this_year), dtype=bool))
                    & (
                        ~np.asarray(
                            person("is_ssi_disabled", period.this_year), dtype=bool
                        )
                    )
                )
                aged_blind_disabled = where(
                    b6_turned_65,
                    True,
                    where(b6_not_yet_65, False, aged_blind_disabled),
                )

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
        branch_name = getattr(person.simulation, "branch_name", "default")
        # Preserve Batch 2 carry-forward on medicaid_ltss_is_hospital_inpatient
        # for NJ/CO while scoping it to the input month for Batch 3 (GA/IN/ID).
        raw_hospital = ltss_is_hospital_inpatient_at(person, period, parameters)
        hosp_holder = (
            person.get_holder("medicaid_ltss_is_hospital_inpatient")
            if getattr(person, "simulation", None) is not None
            else None
        )
        hosp_input_periods = (
            hosp_holder.get_input_periods(branch_name=branch_name)
            if hosp_holder is not None
            else ()
        )
        hosp_var = (
            person.simulation.tax_benefit_system.variables.get(
                "medicaid_ltss_is_hospital_inpatient"
            )
            if getattr(person, "simulation", None) is not None
            else None
        )
        hosp_has_formula = hosp_var is not None and (
            (
                hosp_var.get_formula(period) is not None
                and not _ltss_formula_returned_none(
                    getattr(person, "simulation", None), hosp_holder, period
                )
            )
            or (
                hosp_var.get_formula(period) is None
                and (
                    bool(getattr(hosp_var, "adds", None))
                    or bool(getattr(hosp_var, "subtracts", None))
                )
            )
        )
        # 441 IAC 75.82(2)(b)-(c), (4)(c)-(d), Approved SPA IA-25-0031 § C.1.a
        # (eff. Jan. 1, 2026), Iowa HHS Employees' Manual Title 8 Ch. I p. 17,
        # & 42 CFR § 435.602:
        # - Iowa: under Approved SPA IA-25-0031 § C.1.a.i.(1), same-room
        #   institutionalized spouses are evaluated as living together or
        #   separately whichever is more advantageous (with no waiting period);
        #   we fail closed as UNMODELED whenever ia_medicaid_ltss_spouses_share_same_room
        #   is reported (even if only one spouse opts into INSTITUTIONAL). In
        #   the calendar month of marital separation (defaulting to simultaneous
        #   institutional admission even when only one spouse opts into
        #   INSTITUTIONAL, under 441 IAC 75.82(4)(d) and conflict
        #   us-ia:medicaid-ltss-entry-month-different-facility-couple), couples
        #   fail closed as UNMODELED unless explicit
        #   medicaid_ltss_is_month_of_marital_separation=False establishes
        #   prior-month separation under IA-25-0031 § C.1.a & 42 CFR § 435.602;
        #   spouses in separate rooms or different facilities are budgeted
        #   individually after the separation month (including delayed first
        #   applications).
        # - Nevada and South Carolina (42 CFR § 435.602(a)(2)(iii)-(iv), NV MAM
        #   E-245.2.1, S.C. Code Regs. 126-365(H)): states may elect couple or
        #   individual budgeting (whichever is more advantageous) when both
        #   spouses share the same room; we fail closed as UNMODELED when the
        #   marital unit reports sharing a room or both spouses enter
        #   concurrently in the same admission/separation month (even if only
        #   one spouse opts into INSTITUTIONAL), while budgeting staggered
        #   admissions and post-admission separate-room couples individually.
        is_admission_month = person(
            "medicaid_ltss_is_month_of_institutional_admission", period
        )
        # Check BEFORE evaluating medicaid_ltss_is_month_of_marital_separation
        # (which populates the holder with default_value) whether the input
        # array is actually still present (e.g., not removed by delete_arrays).
        sep_sim = getattr(person, "simulation", None)
        sep_keep_marker = True
        sep_is_reformed = False
        if sep_sim is not None:
            sep_b = getattr(sep_sim, "branch_name", "default")
            sep_h = person.get_holder("medicaid_ltss_is_month_of_marital_separation")
            sep_v = sep_sim.tax_benefit_system.variables.get(
                "medicaid_ltss_is_month_of_marital_separation"
            )
            from policyengine_us.system import system as _baseline_system

            sep_base = _baseline_system.variables.get(
                "medicaid_ltss_is_month_of_marital_separation"
            )
            sep_fn = sep_v.get_formula(period) if sep_v is not None else None
            sep_base_fn = sep_base.get_formula(period) if sep_base is not None else None
            sep_abolished = False
            try:
                ab_node = sep_sim.tax_benefit_system.parameters(period).gov.abolitions
                if "medicaid_ltss_is_month_of_marital_separation" in ab_node and bool(
                    ab_node["medicaid_ltss_is_month_of_marital_separation"]
                ):
                    sep_abolished = True
            except Exception:
                pass
            sep_expired = (
                sep_v is not None
                and getattr(sep_v, "end", None) is not None
                and period.start.date > sep_v.end
            )
            sep_is_reformed = sep_v is not None and (
                sep_abolished
                or sep_expired
                or getattr(sep_v, "is_neutralized", False)
                or getattr(sep_v, "is_deleted", False)
                or bool(getattr(sep_v, "adds", None))
                or bool(getattr(sep_v, "subtracts", None))
                or (
                    sep_fn is not sep_base_fn
                    and (
                        sep_fn is None
                        or sep_base_fn is None
                        or getattr(sep_fn, "__code__", None)
                        != getattr(sep_base_fn, "__code__", None)
                    )
                )
            )
            sep_known_ps = (
                set(sep_h.get_known_periods(branch_name=sep_b))
                if sep_h is not None
                else set()
            )
            sep_in_ps = (
                set(sep_h.get_input_periods(branch_name=sep_b)) & sep_known_ps
                if sep_h is not None
                else set()
            )
            sep_has_input = any(
                ip.start <= period.stop and period.start <= ip.stop for ip in sep_in_ps
            )
            if not sep_is_reformed and not sep_has_input:
                sep_keep_marker = False
        raw_sep_flag = person("medicaid_ltss_is_month_of_marital_separation", period)
        if sep_sim is not None and sep_expired:
            raw_sep_flag = np.full(
                person.count,
                bool(getattr(sep_v, "default_value", False)),
                dtype=bool,
            )
        sep_explicit_mask = np.asarray(
            person("medicaid_ltss_marital_separation_explicit_marker", period),
            dtype=bool,
        )
        if sep_is_reformed:
            sep_explicit_mask = np.ones_like(sep_explicit_mask, dtype=bool)
        elif not sep_keep_marker:
            sep_explicit_mask = np.zeros_like(sep_explicit_mask, dtype=bool)
        # Apply any active `defined_for` mask ONLY when omitted rows need fallback,
        # preserving Core's direct-input precedence without evaluating `defined_for`
        # unnecessarily when every row is already explicit.
        sep_fallback = is_admission_month
        if (
            sep_sim is not None
            and not sep_is_reformed
            and not np.all(sep_explicit_mask)
            and sep_v is not None
            and getattr(sep_v, "defined_for", None) is not None
        ):
            sep_defined_mask = np.asarray(
                sep_sim.calculate(sep_v.defined_for, period, map_to=sep_v.entity.key)
                > 0,
                dtype=bool,
            )
            sep_fallback = where(
                sep_defined_mask,
                is_admission_month,
                bool(getattr(sep_v, "default_value", False)),
            )
        resolved_sep = where(sep_explicit_mask, raw_sep_flag, sep_fallback)
        couple_in_separation_month = person.marital_unit.any(
            sep_explicit_mask & raw_sep_flag
        ) | person.marital_unit.all(resolved_sep)
        both_institutional = person.marital_unit.sum(institutional) == 2
        both_in_institution = (
            person.marital_unit.sum(setting == settings.INSTITUTIONAL) == 2
        )
        both_entering_institutional = both_institutional | person.marital_unit.all(
            is_admission_month
        )
        same_room_reported = (
            (
                (state == states.IA)
                & person.marital_unit(
                    "ia_medicaid_ltss_spouses_share_same_room", period
                )
            )
            | (
                (state == states.NV)
                & person.marital_unit(
                    "nv_medicaid_ltss_spouses_share_same_room", period
                )
            )
            | (
                (state == states.SC)
                & person.marital_unit(
                    "sc_medicaid_ltss_spouses_share_same_room", period
                )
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
        ia_nv_sc_unmodeled_couple = same_room_reported | (
            (person.marital_unit.nb_persons() == 2)
            & ((state == states.IA) | (state == states.NV) | (state == states.SC))
            & both_entering_institutional
            & couple_in_separation_month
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
        annual_age = person("age", period.this_year)
        monthly_age_explicit = person(
            "medicaid_ltss_monthly_age_explicit_marker", period
        )
        # If an unrelated household supplies monthly_age directly, Core pads
        # omitted adult rows with 0 in the monthly_age holder; restore annual
        # age ONLY when monthly_age was NOT explicitly supplied for this person
        # (preserving explicit monthly_age=0 infants instead of defaulting to 40).
        effective_age = where(
            (monthly_age == 0) & (~monthly_age_explicit) & (annual_age > 0),
            annual_age,
            monthly_age,
        )
        birth_month = person("social_security_birth_month", period.this_year)
        birth_day = person("social_security_birth_day", period.this_year)
        cur_month = period.start.month
        # Under 20 CFR 416.120(c)(4) and SSA POMS SI 01310.115, an individual
        # born on the 1st of a month attains age 18 on the last day of the
        # preceding month, so parental deeming has already ended by the birth
        # month. When effective_age is strictly fractional above 18 (e.g.
        # 18.01 in Jan for a Dec 31 birth or 18.58 in Jul for a Dec 1 birth),
        # age 18 has already been attained so deeming applies only if still in
        # the birth month itself (or birth_month == 0 within < 18 + 1/12).
        # When effective_age == 18 exactly (annual age=18), birth_month >
        # cur_month indicates the applicant is still 17 in cur_month unless
        # an explicit birth_year (or non-default annual age) places them past
        # 18 in the prior calendar year.
        born_first_of_cur_month = (birth_month == cur_month) & (birth_day == 1)
        exact_int_18 = np.abs(effective_age - 18.0) <= 1e-6
        frac_in_month_18 = (effective_age > 18.0 + 1e-6) & (
            effective_age < 18.0 + (1.0 / 12.0) - 1e-6
        )
        sim_age = getattr(person, "simulation", None)
        bn_age = getattr(sim_age, "branch_name", "default")
        has_by_input = False
        has_age_input = False
        if sim_age is not None:
            if "birth_year" in sim_age.tax_benefit_system.variables:
                by_h = person.get_holder("birth_year")
                has_by_input = by_h is not None and (
                    period.this_year in set(by_h.get_input_periods(branch_name=bn_age))
                )
            age_h = person.get_holder("age")
            has_age_input = age_h is not None and (
                period.this_year in set(age_h.get_input_periods(branch_name=bn_age))
            )
        birth_year = person("birth_year", period.this_year)
        # Never derive birth_year from default age=40 when caller supplied
        # explicit monthly_age=18 without annual age or birth_year.
        use_birth_year_prior = has_by_input | (has_age_input & (~monthly_age_explicit))
        turned_18_prior_year = (
            use_birth_year_prior
            & (birth_year > 0)
            & ((period.start.year - birth_year) > 18)
        )
        # Under 20 CFR 416.120(c)(4) and SSA POMS SI 01310.115, a person born
        # on January 1 attains age 18 on December 31 of the preceding year, so
        # December of that attainment year (period.start.year - birth_year == 17,
        # or explicit monthly_age=18 without a birth_year placing them >= 18)
        # is still the attainment month during which parental deeming applies.
        born_jan_1_attains_in_dec = (
            (cur_month == 12)
            & (birth_month == 1)
            & (birth_day == 1)
            & ~(
                use_birth_year_prior
                & (birth_year > 0)
                & ((period.start.year - birth_year) >= 18)
            )
        )
        born_first_of_next_month = (
            (birth_day == 1) & (birth_month == cur_month + 1) & ~turned_18_prior_year
        ) | born_jan_1_attains_in_dec
        nv_sc_minor_deemable_age = (
            (effective_age < 18)
            | (
                exact_int_18
                & ~turned_18_prior_year
                & (
                    (birth_month == 0)
                    | (birth_month > cur_month)
                    | ((birth_month == cur_month) & ~born_first_of_cur_month)
                    | born_jan_1_attains_in_dec
                )
            )
            | (
                frac_in_month_18
                & (
                    (birth_month == 0)
                    | ((birth_month == cur_month) & ~born_first_of_cur_month)
                    | born_first_of_next_month
                )
            )
        )
        ia_nv_sc_unmodeled_minor = ((state == states.IA) & (effective_age < 21)) | (
            (person.marital_unit.nb_persons() == 1)
            & is_admission_month
            & ((state == states.NV) | (state == states.SC))
            & nv_sc_minor_deemable_age
        )
        hosp_has_period_input = (
            hosp_has_formula
            or period in hosp_input_periods
            or period.this_year in hosp_input_periods
        )
        batch3_4_state = (
            (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
        )
        effective_hospital = (
            raw_hospital
            if hosp_has_period_input
            else where(batch3_4_state, False, raw_hospital)
        )

        # Preserve exact float64 individual countable income for sub-cent
        # cap comparisons (GA same-facility couple cap and WA special-income
        # vs medically-needy routing) when medicaid_ltss_individual_countable_income
        # is unmodified and has no direct input.
        def _recover_cents_sil(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        income_exact64 = _recover_cents_sil(income)
        sil_exact64 = _recover_cents_sil(special_income_limit)
        sim = getattr(person, "simulation", None)
        branch_name = getattr(sim, "branch_name", "default")
        if sim is not None and np.any((state == states.GA) | (state == states.WA)):
            from policyengine_us.system import system as _baseline_system

            def _unmodified_no_direct_input(vname):
                h = person.get_holder(vname)
                if h is not None and period in h.get_input_periods(
                    branch_name=branch_name
                ):
                    return False
                v_obj = sim.tax_benefit_system.variables.get(vname)
                b_obj = _baseline_system.variables.get(vname)
                if v_obj is None or b_obj is None:
                    return False
                if getattr(v_obj, "is_neutralized", False) or getattr(
                    v_obj, "is_deleted", False
                ):
                    return False
                try:
                    ab = parameters(period).gov.abolitions
                    if vname in ab and bool(ab[vname]):
                        return False
                except Exception:
                    pass
                v_end = getattr(v_obj, "end", None)
                b_end = getattr(b_obj, "end", None)
                if v_end != b_end:
                    p_start = str(period.start)
                    if (v_end is not None and str(v_end) < p_start) != (
                        b_end is not None and str(b_end) < p_start
                    ):
                        return False
                if (
                    getattr(v_obj, "defined_for", None)
                    != getattr(b_obj, "defined_for", None)
                    or getattr(v_obj, "default_value", None)
                    != getattr(b_obj, "default_value", None)
                    or getattr(v_obj, "adds", None) != getattr(b_obj, "adds", None)
                    or getattr(v_obj, "subtracts", None)
                    != getattr(b_obj, "subtracts", None)
                ):
                    return False
                vf = v_obj.get_formula(period)
                bf = b_obj.get_formula(period)
                return vf is bf or (
                    vf is not None
                    and bf is not None
                    and getattr(vf, "__code__", None) == getattr(bf, "__code__", None)
                )

            if _unmodified_no_direct_input("medicaid_ltss_individual_countable_income"):
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_individual_countable_income import (
                    _compute_individual_income_and_id_non_fsi_cp,
                )

                income_exact64, _ = _compute_individual_income_and_id_non_fsi_cp(
                    person, period, parameters
                )
        # Georgia PAMMS §§ 2502, 2503, 2510: during the admission month,
        # dual-institutional couples use an unmodeled $3,000 couple resource
        # limit and fail closed; after admission, individual $2,000 resource
        # and strict < 300% income caps apply first, so same-facility couples
        # only fail closed when at least one spouse fails the individual
        # income cap (invoking the unmodeled same-facility couple income cap).
        ga_ind_cap64 = round(
            float(p.ga.special_income_limit.rate)
            * float(parameters(period).gov.ssa.ssi.amount.individual),
            2,
        )
        ga_spouse_cap64 = where(sil_exact64 > 0.0, sil_exact64, ga_ind_cap64)
        ga_same_facility_needs_couple_cap = (
            (state == states.GA)
            & person.marital_unit(
                "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
                period,
            )
            & person.marital_unit.any(
                np.round(income_exact64, 9) >= np.round(ga_spouse_cap64, 9)
            )
        )
        person_admission_month = person(
            "medicaid_ltss_is_month_of_institutional_admission", period
        )

        def _resolve_initial_default_flag(flag_name, marker_name):
            # CoreSimulation._calculate (hooked in policyengine_us.system)
            # resolves sparse initial-default timing flags dynamically using
            # Core's exact formula/adds/subtracts/defined_for semantics.
            return person(flag_name, period)

        def _is_explicit_flag_true(flag_name, marker_name):
            raw_flag = np.asarray(person(flag_name, period), dtype=bool)
            sim_obj = getattr(person, "simulation", None)
            if sim_obj is None:
                return np.zeros_like(raw_flag, dtype=bool)
            b_name = getattr(sim_obj, "branch_name", "default")
            flag_h = person.get_holder(flag_name)
            marker_h = person.get_holder(marker_name)
            if flag_h is None or period not in flag_h.get_input_periods(
                branch_name=b_name
            ):
                return np.zeros_like(raw_flag, dtype=bool)
            if marker_h is not None and period in marker_h.get_input_periods(
                branch_name=b_name
            ):
                return raw_flag & np.asarray(person(marker_name, period), dtype=bool)
            return raw_flag

        ky_couple_separation_month = _resolve_initial_default_flag(
            "ky_medicaid_ltss_is_month_of_institutional_separation",
            "ky_medicaid_ltss_institutional_separation_explicit_marker",
        )
        ky_explicit_sep_unmodeled = (
            (state == states.KY)
            & ~person("medicaid_ltss_has_community_spouse", period)
            & _is_explicit_flag_true(
                "ky_medicaid_ltss_is_month_of_institutional_separation",
                "ky_medicaid_ltss_institutional_separation_explicit_marker",
            )
        )
        ky_on_magi_flag = np.asarray(
            person("ky_medicaid_ltss_receives_magi_medicaid", period), dtype=bool
        )
        sim_mc = getattr(person, "simulation", None)
        b_mc = (
            getattr(sim_mc, "branch_name", "default")
            if sim_mc is not None
            else "default"
        )
        ky_magi_h = (
            person.get_holder("ky_medicaid_ltss_receives_magi_medicaid")
            if sim_mc is not None
            else None
        )
        ky_magi_mk_h = (
            person.get_holder("ky_medicaid_ltss_receives_magi_medicaid_explicit_marker")
            if sim_mc is not None
            else None
        )
        if ky_magi_mk_h is not None and period in ky_magi_mk_h.get_input_periods(
            branch_name=b_mc
        ):
            ky_magi_explicit_row = np.asarray(
                person(
                    "ky_medicaid_ltss_receives_magi_medicaid_explicit_marker", period
                ),
                dtype=bool,
            )
        elif ky_magi_h is not None and period in ky_magi_h.get_input_periods(
            branch_name=b_mc
        ):
            ky_magi_explicit_row = np.ones(person.count, dtype=bool)
        else:
            ky_magi_explicit_row = np.zeros(person.count, dtype=bool)
        mc_h = person.get_holder("medicaid_category") if sim_mc is not None else None
        ky_cat_is_magi = np.zeros(person.count, dtype=bool)
        ky_explicit_abd_cat = np.zeros(person.count, dtype=bool)
        if mc_h is not None and period.this_year in mc_h.get_input_periods(
            branch_name=b_mc
        ):
            mc_val = person("medicaid_category", period.this_year)
            mc_vals = mc_val.possible_values
            ky_cat_is_magi = (
                (mc_val == mc_vals.PREGNANT)
                | (mc_val == mc_vals.PARENT)
                | (mc_val == mc_vals.ADULT)
                | (mc_val == mc_vals.INFANT)
                | (mc_val == mc_vals.YOUNG_CHILD)
                | (mc_val == mc_vals.OLDER_CHILD)
                | (mc_val == mc_vals.YOUNG_ADULT)
            )
            ky_explicit_abd_cat = (
                (mc_val == mc_vals.SSI_RECIPIENT)
                | (mc_val == mc_vals.SENIOR_OR_DISABLED)
                | (mc_val == mc_vals.WORKING_DISABLED_BUY_IN)
            )
        ky_on_magi_medicaid = np.where(
            ky_magi_explicit_row,
            ky_on_magi_flag,
            ky_cat_is_magi,
        )
        ky_abd_medicaid_participant = (
            aged_blind_disabled | ky_explicit_abd_cat
        ) & ~ky_on_magi_medicaid
        same_facility_unmodeled_couple = (
            ia_nv_sc_unmodeled_couple | ky_explicit_sep_unmodeled
        ) | (
            (person.marital_unit.nb_persons() == 2)
            & (
                (
                    (
                        (state == states.NJ)
                        | (state == states.WY)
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
                | ((state == states.RI) & both_institutional)
                | ((state == states.WV) & both_in_institution)
                | (
                    (state == states.GA)
                    & (
                        person.marital_unit(
                            "ga_medicaid_ltss_is_month_of_admission",
                            period,
                        )
                        | person.marital_unit.all(person_admission_month)
                        | ga_same_facility_needs_couple_cap
                    )
                )
                | (
                    (state == states.KY)
                    & ~person("medicaid_ltss_has_community_spouse", period)
                    & (
                        ky_couple_separation_month
                        | (
                            person.marital_unit(
                                "ky_medicaid_ltss_spouses_share_same_room", period
                            )
                            & person.marital_unit(
                                "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
                                period,
                            )
                            & (
                                person.marital_unit.sum(ky_abd_medicaid_participant)
                                >= 2
                            )
                        )
                    )
                )
            )
        )
        # GA PAMMS § 2502 and IN Medicaid PM § 2635.10.00 (pp. 66-67):
        # parental resource deeming applies during the actual admission month
        # only when an unmarried child lived with a qualifying co-resident
        # ineligible parent (medicaid_ltss_has_deemable_parent_in_admission_month),
        # and ends in the month following admission (even if the child's first
        # application is delayed to a post-admission month). Under IN PM
        # § 2635.10.00 p. 66, parental resources are considered through the
        # month the child turns 18 unless the child turns 18 on the first day
        # of the month (social_security_birth_day == 1); under p. 67, parental
        # resources are exempt beginning in the month of birth if an infant
        # remains institutionalized/hospitalized in the following month.
        _raw_monthly_age = person("monthly_age", period)
        _annual_age = person("age", period.this_year)
        _sim_ma = getattr(person, "simulation", None)
        _ma_h = person.get_holder("monthly_age") if _sim_ma is not None else None
        _ma_bn = getattr(_sim_ma, "branch_name", "default")
        _ma_has_in = _ma_h is not None and bool(
            _ma_h.get_input_periods(branch_name=_ma_bn)
        )
        if _ma_has_in:
            from policyengine_us.tools.ltss_inputs import (
                ltss_monthly_age_explicit_mask,
            )

            _ma_row_exp = ltss_monthly_age_explicit_mask(_sim_ma, _ma_h, period)
            if _ma_row_exp is not None and _ma_row_exp.shape == _raw_monthly_age.shape:
                monthly_age = where(_ma_row_exp, _raw_monthly_age, _annual_age)
            else:
                _age_h = person.get_holder("age")
                _by_h = person.get_holder("birth_year")
                _has_explicit_annual = (
                    _age_h is not None
                    and bool(_age_h.get_input_periods(branch_name=_ma_bn))
                ) or (
                    _by_h is not None
                    and bool(_by_h.get_input_periods(branch_name=_ma_bn))
                )
                monthly_age = (
                    where(
                        (_raw_monthly_age == 0) & (_annual_age > 0),
                        _annual_age,
                        _raw_monthly_age,
                    )
                    if _has_explicit_annual
                    else _raw_monthly_age
                )
        else:
            monthly_age = _raw_monthly_age
        in_birth_month_exempt = (
            (state == states.IN)
            & (monthly_age == 0)
            & person(
                "in_medicaid_ltss_is_institutionalized_from_birth_through_following_month",
                period,
            )
        )
        has_deemable_parent_in_admission = person(
            "medicaid_ltss_has_deemable_parent_in_admission_month", period
        )
        birth_month = person("social_security_birth_month", period.this_year)
        birth_day = person("social_security_birth_day", period.this_year)
        cur_month = period.start.month
        in_turning_18_deemable = (monthly_age == 18) & (
            ((birth_month > 0) & (birth_month > cur_month))
            | (((birth_month == 0) | (birth_month == cur_month)) & (birth_day != 1))
        )
        ga_in_minor_deemable_age = (
            (state == states.GA)
            & ((monthly_age < 18) | ((monthly_age == 18) & (birth_month > cur_month)))
        ) | ((state == states.IN) & ((monthly_age < 18) | in_turning_18_deemable))
        ga_in_unmodeled_admission_month_minor = (
            ga_in_minor_deemable_age
            & (person.marital_unit.nb_persons() == 1)
            & has_deemable_parent_in_admission
            & (~in_birth_month_exempt)
        )
        # AHCCCS MA521.C: Arizona evaluates a hospitalized applicant using the
        # living arrangement immediately before hospital admission — anyone
        # transferring from a qualifying nursing facility, ICF/IID, qualifying
        # hospital LTC bed, qualifying hospice, or age-eligible IMD (under 21,
        # age 21 for individuals who were receiving qualifying inpatient
        # psychiatric services immediately before turning 21 and continue to
        # require them up to age 22, with BOTH
        # medicaid_ltss_is_temporary_hospitalization_from_imd and
        # az_medicaid_ltss_imd_continuing_from_before_age_21 set to True per
        # 42 U.S.C. § 1396d(h)(1)(C), or 65+ per 42 U.S.C. § 1396d(a)(B) and
        # A.A.C. R9-28-406) retains LTSS institutional setting (SPECIAL_INCOME),
        # while acute-only hospital admissions (and non-continuing 21-64 IMD
        # transfers) remain unmodeled.
        is_temp_hosp_from_ltss_facility = person(
            "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
            period,
        ) | person(
            "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
            period,
        )
        person_age = monthly_age
        az_temp_hosp_from_qualifying_ltss_setting = (
            is_temp_hosp_from_ltss_facility
            | person(
                "medicaid_ltss_is_temporary_hospitalization_from_hospital_ltc_bed",
                period,
            )
            | person("medicaid_ltss_is_temporary_hospitalization_from_hospice", period)
            | (
                person("medicaid_ltss_is_temporary_hospitalization_from_imd", period)
                & (
                    (person_age < 21)
                    | (
                        (person_age < 22)
                        & person(
                            "az_medicaid_ltss_imd_continuing_from_before_age_21",
                            period,
                        )
                    )
                    | (person_age >= 65)
                )
            )
        )
        # AR DHS MS E-502 & MS H-490: when both spouses enter or reenter a
        # nursing facility in the same month (excluding acute-care hospital
        # inpatients and staggered admissions where one spouse was already a
        # continuing NF resident), the $3,000 couple resource standard applies
        # for the month of entry (unmodeled couple budget)—including when the
        # other spouse pays privately or leaves before 30 days—while post-entry
        # months (including delayed first applications and staggered entries)
        # evaluate each spouse individually against $2,000.
        ar_nf_resident = institutional & ~person(
            "medicaid_ltss_is_hospital_inpatient", period
        )
        ar_entry_month = _resolve_initial_default_flag(
            "ar_medicaid_ltss_is_month_of_institutional_entry",
            "ar_medicaid_ltss_entry_month_explicit_marker",
        )
        ar_same_fac = person.marital_unit(
            "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
            period,
        )
        ar_both_nf = person.marital_unit.sum(ar_nf_resident) == 2
        ar_both_entering = person.marital_unit.sum(ar_nf_resident & ar_entry_month) == 2
        ar_any_continuing_nf = person.marital_unit.any(~ar_entry_month)
        ar_entry_month_unmodeled_couple = (
            (state == states.AR)
            & (person.marital_unit.nb_persons() == 2)
            & ~person.marital_unit.any(
                person("medicaid_ltss_is_hospital_inpatient", period)
            )
            & (
                ar_both_entering
                | (
                    ~ar_both_nf
                    & ~ar_any_continuing_nf
                    & (
                        ar_same_fac
                        | ~person("medicaid_ltss_has_community_spouse", period)
                    )
                    & ar_entry_month
                )
            )
        )
        # OAC 317:35-9-65 and 317:35-7-36: Oklahoma deems parental income and
        # resources through the month of separation for unmarried minors under
        # age 18 entering NF/ICF-IID from the parental home outside TEFRA.
        ok_minor_sep_month = _resolve_initial_default_flag(
            "ok_medicaid_ltss_is_month_of_separation_from_parents",
            "ok_medicaid_ltss_minor_separation_explicit_marker",
        )
        _raw_ma_ok_ky = person("monthly_age", period)
        _ann_age_ok_ky = person("age", period.this_year)
        _eff_ma_ok_ky = where(
            (_raw_ma_ok_ky == 0) & (_ann_age_ok_ky > 0), _ann_age_ok_ky, _raw_ma_ok_ky
        )
        ok_unmodeled_entry_month_minor = (
            (state == states.OK)
            & (_eff_ma_ok_ky < 18)
            & (person.marital_unit.nb_persons() == 1)
            & ok_minor_sep_month
        )
        # 907 KAR 20:040 § 1 and Kentucky DCBS MS 1820: parental income and
        # resources are deemed in the separation month (and applicable
        # retroactive months) for unmarried minors under age 18.
        ky_minor_sep_month = _resolve_initial_default_flag(
            "ky_medicaid_ltss_is_month_of_separation_from_parents",
            "ky_medicaid_ltss_minor_separation_explicit_marker",
        )
        ky_unmodeled_entry_month_minor = (
            (state == states.KY)
            & (_eff_ma_ok_ky < 18)
            & (person.marital_unit.nb_persons() == 1)
            & ky_minor_sep_month
        )
        # 907 KAR 20:005 § 1(3)(c)3: when gross income exceeds 300% of SSI,
        # Kentucky ICF/IID eligibility compares income against the cost of
        # care; the screen conservatively fails closed to UNMODELED for all
        # flagged ICF/IID applicants rather than partially modeling sub-300%
        # ICF/IID cases.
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
            & (person("monthly_age", period) < 21)
            & (person.marital_unit.nb_persons() == 1)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("sd_medicaid_ltss_is_month_of_institutional_entry", period)
            & ~person(
                "sd_medicaid_ltss_child_continuously_hospitalized_from_birth",
                period,
            )
        )
        unmodeled_hospital_inpatient = (
            (
                ((state == states.NJ) | (state == states.GA) | (state == states.ID))
                & effective_hospital
            )
            | (
                (state == states.AZ)
                & (~az_temp_hosp_from_qualifying_ltss_setting)
                & effective_hospital
            )
            | (
                (
                    (state == states.OK)
                    | (state == states.AR)
                    | (state == states.IA)
                    | (state == states.PA)
                    | (state == states.MN)
                    | (state == states.MO)
                    | (state == states.CT)
                    | (state == states.IL)
                )
                & raw_hospital
            )
        )
        # IDAPA 16.03.05.762: for a non-FSI married couple (no community
        # spouse) where either spouse receives SSI/AABD cash or has an
        # approved SSI/AABD application, income and resources are mutually
        # available in the separation month (unmodeled couple SSI budget);
        # fail closed for entry-month cases and model post-separation
        # continuing months individually without CP splitting.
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
        # Wyoming EOM M901 § 14 exempts minors actively receiving SSI while
        # institutionalized (explicit monthly `ssi` > 0 for the institutional
        # month, never auto-simulated community SSI or prior-admission annual
        # `ssi_reported`) from entry-month parental income deeming.
        wy_ssi_explicit = np.zeros_like(aged_blind_disabled, dtype=bool)
        if np.any(state == states.WY):
            _wy_sim_ssi = getattr(person, "simulation", None)
            _wy_bn_ssi = getattr(_wy_sim_ssi, "branch_name", "default")
            if _wy_sim_ssi is not None:
                _ssi_h = person.get_holder("ssi")
                _ssi_in_ps = (
                    set(_ssi_h.get_input_periods(branch_name=_wy_bn_ssi))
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
        # Wyoming State Hospital (IMD) inpatient psychiatric coverage under
        # 42 U.S.C. § 1396d(a)(14), (16), (B), (h)(1)(C) and Wyoming State
        # Plan Attachment 3.1-A Item 16 / S13 applies to ages < 21 (plus age
        # 21 continuing qualifying treatment begun before age 21 until age 22)
        # or >= 65; other ages 21-64 fail closed as UNMODELED.
        wy_imd_age_21_continuation = (
            (_pa_eff_age >= 21)
            & (
                (_pa_eff_age < 22)
                | ((_pa_eff_age == 22) & (_wy_day1_prev_mo | _wy_attains_mid_month))
            )
            & person("wy_medicaid_ltss_imd_continuing_from_before_age_21", period)
        )
        _wy_pre21_flag = np.asarray(
            person("wy_medicaid_ltss_imd_has_pre_age_21_service_days", period),
            dtype=bool,
        )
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
                        ax_exp_mask = np.zeros(person.count, dtype=bool)
                        _ax_w = _wy_sit.get("axes")
                        if isinstance(_ax_w, (list, tuple)):
                            import operator as _op_wy

                            for _dg in _ax_w:
                                if not isinstance(_dg, (list, tuple)):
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
                                        try:
                                            _a_idx = _op_wy.index(_ai.get("index", 0))
                                        except TypeError:
                                            _a_idx = 0
                                        ax_exp_mask[_a_idx :: len(pids_w)] = True
                        fl_w = []
                        for pid_w in pids_w:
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
                        return (
                            np.tile(bm_w, rep_w) if rep_w > 1 else bm_w
                        ) | ax_exp_mask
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
        ky_eff_age = np.zeros(person.count, dtype=np.float32)
        ky_parent_qualifies = np.zeros(person.count, dtype=bool)
        ky_is_pregnant_month = np.zeros(person.count, dtype=bool)
        if np.any(state == states.KY):
            from policyengine_us.variables.household.demographic.person._parent_links import (
                co_resident_parent_indices,
                linked_child_count,
            )

            ky_raw_ma = person("monthly_age", period)
            ky_ann_age = person("age", period.this_year)
            ky_eff_age = where(
                (ky_raw_ma == 0) & (ky_ann_age > 0), ky_ann_age, ky_raw_ma
            )
            # 42 U.S.C. § 1396d(a)(ii) & 42 CFR § 435.4: caretaker/parent
            # eligibility looks to living with a dependent child (using monthly
            # age when supplied) regardless of which tax unit claims the child.
            ky_p_parent = parameters(
                period.this_year
            ).gov.hhs.medicaid.eligibility.categories.parent
            ky_dc = ky_p_parent.dependent_child
            ky_st_str = person.household("state_code_str", period.this_year)
            ky_child_age = ky_eff_age
            ky_child_age_ok = (ky_child_age < ky_dc.age_limit[ky_st_str]) | (
                ky_dc.student_option[ky_st_str].astype(bool)
                & person("is_full_time_student", period.this_year)
                & (ky_child_age < ky_dc.student_age_limit)
            )
            ky_linked_parent = (
                linked_child_count(person, period.this_year, ky_child_age_ok) > 0
            )
            # Evaluate foster-care exclusion at eligibility month `period`
            # (unless `is_child_of_medicaid_caretaker` is explicitly input,
            # neutralized, abolished, or reformed) so a later-month foster
            # placement (e.g. August) never strips July caretaker eligibility
            # (42 C.F.R. § 435.4 — Batch 6 R70 P1 #3).
            _ky_in_foster = np.asarray(person("is_in_foster_care", period), dtype=bool)
            _ky_elects_any_adult = ky_p_parent.caretaker_relative.any_adult_option[
                ky_st_str
            ].astype(bool)
            _ky_excluded_foster = _ky_in_foster & (~_ky_elects_any_adult)
            _ky_use_annual_caretaker = False
            _ky_abolished_in_period = False
            try:
                _ky_sim = person.simulation
                _ky_cm_h = (
                    _ky_sim.get_holder("is_child_of_medicaid_caretaker")
                    if _ky_sim is not None
                    else None
                )
                if _ky_cm_h is not None:
                    _ky_bn = getattr(_ky_sim, "branch_name", "default")
                    _ky_cm_v = _ky_cm_h.variable
                    _ky_cm_in = set(_ky_cm_h.get_input_periods(branch_name=_ky_bn))
                    _ky_abol_node = getattr(parameters(period).gov, "abolitions", None)
                    if _ky_abol_node is not None and bool(
                        getattr(
                            _ky_abol_node,
                            "is_child_of_medicaid_caretaker",
                            False,
                        )
                    ):
                        _ky_abolished_in_period = True
                    elif getattr(_ky_cm_v, "is_neutralized", False):
                        _ky_use_annual_caretaker = True
                    elif any(
                        p_in.start <= period.start and p_in.stop >= period.stop
                        for p_in in _ky_cm_in
                    ):
                        _ky_use_annual_caretaker = True
                    else:
                        from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent.is_child_of_medicaid_caretaker import (
                            is_child_of_medicaid_caretaker as _base_ky_cm_cls,
                        )

                        _cm_fs = list(getattr(_ky_cm_v, "formulas", {}).values())
                        _cm_codes = [getattr(f, "__code__", None) for f in _cm_fs]
                        _base_code = getattr(_base_ky_cm_cls.formula, "__code__", None)
                        if (
                            _cm_codes != [_base_code]
                            or getattr(_ky_cm_v, "defined_for", None) is not None
                            or getattr(_ky_cm_v, "end", None) is not None
                        ):
                            _ky_use_annual_caretaker = True
            except Exception:
                _ky_use_annual_caretaker = True
            if _ky_abolished_in_period:
                _ky_dep_child_rel = np.zeros(person.count, dtype=bool)
            elif _ky_use_annual_caretaker:
                _ky_dep_child_rel = np.asarray(
                    person("is_child_of_medicaid_caretaker", period.this_year),
                    dtype=bool,
                )
            else:
                _ky_dep_child_rel = np.asarray(
                    person("is_tax_unit_dependent", period.this_year),
                    dtype=bool,
                ) & (~_ky_excluded_foster)
            ky_dep_child = _ky_dep_child_rel & ky_child_age_ok
            ky_hh_ids = np.asarray(person.household.reference_entity.members_entity_id)
            ky_tu_ids = np.asarray(person.tax_unit.reference_entity.members_entity_id)
            ky_child_pairs = set(
                zip(
                    ky_hh_ids[ky_dep_child].tolist(),
                    ky_tu_ids[ky_dep_child].tolist(),
                )
            )
            ky_lives_with_tu_child = np.array(
                [
                    (h_id, t_id) in ky_child_pairs
                    for h_id, t_id in zip(ky_hh_ids.tolist(), ky_tu_ids.tolist())
                ],
                dtype=bool,
            )
            ky_is_tu_caretaker = np.asarray(
                person("is_tax_unit_head_or_spouse", period.this_year), dtype=bool
            ) & (
                ~np.asarray(
                    person("is_tax_unit_dependent", period.this_year), dtype=bool
                )
            )
            # Also honor explicit own_children_in_household when the parent has
            # unresolved co-resident children not already accounted for by
            # co-resident parent_1_id / parent_2_id links, allowing any
            # co-resident age-qualified child whose second parent slot remains
            # open (not linked to applicant `i` and not already carrying two
            # distinct parent IDs) to satisfy applicant `i`'s unresolved slot
            # even when the child's other parent is also co-resident (42 CFR
            # § 435.4 — Batch 6 R70 P1 #2), while excluding foster children when
            # the state leaves the S25 any-adult caretaker option unchecked.
            ky_linked_all = linked_child_count(person, period.this_year)
            _ky_p1_idx, _ky_p2_idx = co_resident_parent_indices(
                person, period.this_year
            )
            ky_unlinked_mask = (_ky_p1_idx < 0) & (_ky_p2_idx < 0)
            _ky_p1_id = np.asarray(person("parent_1_id", period.this_year))
            _ky_p2_id = np.asarray(person("parent_2_id", period.this_year))
            _ky_both_parents_id = (
                (_ky_p1_id != 0) & (_ky_p2_id != 0) & (_ky_p1_id != _ky_p2_id)
            )
            _ky_open_qual_child = (
                ky_child_age_ok & (~_ky_both_parents_id) & (~_ky_excluded_foster)
            )
            ky_mu_ids = np.asarray(
                person.marital_unit.reference_entity.members_entity_id
            )
            ky_hh_members = {}
            for _idx_m, _h_m in enumerate(ky_hh_ids.tolist()):
                ky_hh_members.setdefault(_h_m, []).append(_idx_m)
            ky_hh_has_qual_child = np.array(
                [
                    any(
                        j != i
                        and _ky_open_qual_child[j]
                        and _ky_p1_idx[j] != i
                        and _ky_p2_idx[j] != i
                        for j in ky_hh_members.get(h_i, ())
                    )
                    for i, h_i in enumerate(ky_hh_ids.tolist())
                ],
                dtype=bool,
            )
            # Batch 6 R66 P1 #2: When any other unlinked non-spouse co-resident
            # (such as an adult 27-year-old offspring in a separate tax unit) is
            # represented in the household, require an actual age-qualified
            # dependent child (`ky_hh_has_qual_child`) rather than blindly
            # accepting `own_children_in_household` without dependent evidence.
            ky_hh_unlinked_mus = {}
            for _h_i, _m_i, _u_i in zip(
                ky_hh_ids.tolist(), ky_mu_ids.tolist(), ky_unlinked_mask.tolist()
            ):
                if _u_i:
                    ky_hh_unlinked_mus.setdefault(_h_i, set()).add(_m_i)
            ky_hh_has_unlinked_other = np.array(
                [
                    any(m != m_i for m in ky_hh_unlinked_mus.get(h_i, ()))
                    for h_i, m_i in zip(ky_hh_ids.tolist(), ky_mu_ids.tolist())
                ],
                dtype=bool,
            )
            ky_unlinked_any_child = (
                _ky_dep_child_rel | (ky_eff_age < 26)
            ) & ky_unlinked_mask
            ky_any_child_hhs = set(ky_hh_ids[ky_unlinked_any_child].tolist())
            ky_hh_has_any_child = (
                np.array(
                    [h_id in ky_any_child_hhs for h_id in ky_hh_ids.tolist()],
                    dtype=bool,
                )
                | ky_hh_has_unlinked_other
            )
            ky_own_child_parent = (
                np.asarray(
                    person("own_children_in_household", period.this_year),
                    dtype=np.int32,
                )
                > ky_linked_all
            ) & (ky_hh_has_qual_child | (~ky_hh_has_any_child))
            ky_meets_deprivation = ~ky_p_parent.requires_deprivation[ky_st_str].astype(
                bool
            ) | np.asarray(
                person("is_single_parent_household", period.this_year), dtype=bool
            )
            ky_parent_qualifies = (
                ky_linked_parent
                | (ky_is_tu_caretaker & ky_lives_with_tu_child)
                | ky_own_child_parent
            ) & ky_meets_deprivation

            # 42 U.S.C. § 1396d(a)(viii): honor monthly pregnancy progression
            # (current_pregnancy_month) per person for the queried month only so
            # a later-month entry never suppresses annual is_pregnant in an
            # earlier month, while runtime set_input overrides cleanly.
            ky_ann_preg = np.asarray(
                person("is_pregnant", period.this_year), dtype=bool
            )
            ky_preg_mo = np.asarray(
                person("current_pregnancy_month", period), dtype=np.int32
            )
            ky_has_mo_preg = np.zeros(person.count, dtype=bool)
            if sim_mc is not None:
                pm_h = person.get_holder("current_pregnancy_month")
                pm_v = (
                    sim_mc.tax_benefit_system.variables.get("current_pregnancy_month")
                    if hasattr(sim_mc, "tax_benefit_system")
                    else None
                )
                pm_reformed = pm_v is not None and (
                    pm_v.get_formula(period) is not None
                    or bool(getattr(pm_v, "adds", None))
                    or bool(getattr(pm_v, "subtracts", None))
                )
                pm_in_ps = (
                    set(pm_h.get_input_periods(branch_name=b_mc))
                    if pm_h is not None
                    else set()
                )
                cov_pm_ps = [
                    pp for pp in pm_in_ps if pp == period or pp.contains(period)
                ]
                if pm_reformed:
                    ky_has_mo_preg[:] = True
                elif cov_pm_ps:
                    pm_rec = getattr(pm_h, "_ltss_set_inputs", None)
                    pm_anc_bns = {b_mc, "default"}
                    _pm_cur_s = sim_mc
                    while _pm_cur_s is not None:
                        pm_anc_bns.add(getattr(_pm_cur_s, "branch_name", "default"))
                        _pm_cur_s = getattr(_pm_cur_s, "parent_branch", None)
                    pm_has_rt = isinstance(pm_rec, (set, frozenset)) and any(
                        bn_r in pm_anc_bns and (p_r == period or p_r.contains(period))
                        for bn_r, p_r in pm_rec
                    )
                    if pm_has_rt:
                        ky_has_mo_preg[:] = True
                    else:
                        from policyengine_core import periods as pe_periods

                        sit_pm = getattr(sim_mc, "situation_input", None) or getattr(
                            sim_mc, "_ltss_builder_input", None
                        )
                        ppl_pm = (
                            sit_pm.get("people", {}) if isinstance(sit_pm, dict) else {}
                        )
                        raw_def_pm = getattr(
                            sim_mc, "default_input_period", None
                        ) or getattr(sim_mc, "_ltss_builder_default_period", None)
                        def_pm = None
                        if raw_def_pm is not None:
                            try:
                                def_pm = pe_periods.period(str(raw_def_pm))
                            except Exception:
                                def_pm = None
                        pm_axes = (
                            sit_pm.get("axes") if isinstance(sit_pm, dict) else None
                        )
                        pids_pm = list(getattr(person, "ids", ()))
                        pm_bkeys = (
                            list(ppl_pm.keys()) if isinstance(ppl_pm, dict) else []
                        )
                        pm_nb = len(pm_bkeys)
                        pm_is_ax = (
                            pm_nb > 0
                            and len(pids_pm) == person.count
                            and person.count >= pm_nb
                            and person.count % pm_nb == 0
                            and all(
                                pids_pm[i] == f"{pm_bkeys[i % pm_nb]}{i // pm_nb}"
                                for i in range(person.count)
                            )
                        )
                        pm_can_map = (
                            len(pids_pm) == person.count
                            and ppl_pm
                            and (pm_is_ax or all(pid in ppl_pm for pid in pids_pm))
                        )
                        if pm_can_map:
                            any_pm_key = False
                            for i_pm, pid_pm in enumerate(pids_pm):
                                opid_pm = pm_bkeys[i_pm % pm_nb] if pm_is_ax else pid_pm
                                pd_pm = ppl_pm.get(opid_pm)
                                if not isinstance(pd_pm, dict):
                                    continue
                                val_pm = pd_pm.get("current_pregnancy_month")
                                if val_pm is None:
                                    continue
                                if isinstance(val_pm, dict):
                                    for k_pm, v_pm in val_pm.items():
                                        if v_pm is None:
                                            continue
                                        try:
                                            pk_pm = pe_periods.period(str(k_pm))
                                        except Exception:
                                            continue
                                        if pk_pm == period or pk_pm.contains(period):
                                            ky_has_mo_preg[i_pm] = True
                                            any_pm_key = True
                                            break
                                elif def_pm is not None and (
                                    def_pm == period or def_pm.contains(period)
                                ):
                                    ky_has_mo_preg[i_pm] = True
                                    any_pm_key = True
                            if isinstance(pm_axes, list) and pm_nb > 0:
                                for dim_pm in pm_axes:
                                    if not isinstance(dim_pm, list):
                                        continue
                                    for ax_pm in dim_pm:
                                        if (
                                            isinstance(ax_pm, dict)
                                            and ax_pm.get("name")
                                            == "current_pregnancy_month"
                                        ):
                                            ax_p_raw_pm = (
                                                ax_pm.get("period") or raw_def_pm
                                            )
                                            try:
                                                ax_p_pm = (
                                                    pe_periods.period(str(ax_p_raw_pm))
                                                    if ax_p_raw_pm is not None
                                                    else None
                                                )
                                            except Exception:
                                                ax_p_pm = None
                                            if ax_p_pm is None or (
                                                ax_p_pm == period
                                                or ax_p_pm.contains(period)
                                            ):
                                                ai_pm = int(ax_pm.get("index", 0))
                                                if 0 <= ai_pm < pm_nb:
                                                    ky_has_mo_preg[ai_pm::pm_nb] = True
                                                    any_pm_key = True
                            if not any_pm_key:
                                ky_has_mo_preg[:] = True
                        else:
                            ky_has_mo_preg[:] = True
            ky_is_pregnant_month = np.where(
                ky_has_mo_preg,
                ky_preg_mo > 0,
                ky_ann_preg,
            )
        if np.any(state == states.KY):
            ky_under_21 = ky_eff_age < 21
        else:
            ky_under_21 = False
        ky_section_1905a_category = (
            aged_blind_disabled
            | ky_under_21
            | ky_is_pregnant_month
            | ky_parent_qualifies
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
                        | (state == states.AR)
                        | (state == states.IA)
                        | (state == states.NV)
                        | (state == states.SC)
                    )
                )
                | wy_institutional_category
                | (state == states.OH)
                | (state == states.AZ)
                | ((state == states.KY) & ky_section_1905a_category)
            )
            & ~same_facility_unmodeled_couple
            & ~ga_in_unmodeled_admission_month_minor
            & ~ar_entry_month_unmodeled_couple
            & ~ok_unmodeled_entry_month_minor
            & ~ky_unmodeled_entry_month_minor
            & ~wy_unmodeled_entry_month_minor
            & ~ky_unmodeled_icf_iid
            & ~sd_same_month_unmodeled_couple
            & ~sd_unmodeled_entry_month_minor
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
        ci_direct_input = (
            countable_h is not None
            and period in countable_h.get_input_periods(branch_name=branch_name)
        )
        ci_reformed_path = False
        if pw_sim is not None:
            from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

            ci_reformed_path = _is_var_reformed(
                pw_sim.tax_benefit_system,
                "medicaid_ltss_countable_income",
                period_obj=period,
            )
        b10_ci_reform_state = (
            (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.KS)
        )
        if _reformed_ci_pw is not None:
            base_pw_inc = np.where(b10_ci_reform_state, _reformed_ci_pw, income_exact64)
        elif _reformed_ind_pw is not None:
            base_pw_inc = np.where(
                b10_ci_reform_state, _reformed_ind_pw, income_exact64
            )
        else:
            base_pw_inc = income_exact64
        # Never let a preprocessed medicaid_ltss_countable_income_override
        # companion override an abolished medicaid_ltss_countable_income
        # variable (e.g. via sim.apply_reform or constructor tbs+reform).
        pathway_income64 = np.where(
            (ci_override >= 0) & (not ci_abol_pw),
            np.asarray(ci_override, dtype=np.float32).astype(np.float64)
            + np.asarray(ci_override_res, dtype=np.float32).astype(np.float64),
            np.asarray(base_pw_inc, dtype=np.float64),
        )
        if (not ci_abol_pw) and (ci_direct_input or ci_reformed_path):
            direct_ci = np.asarray(
                person("medicaid_ltss_countable_income", period), dtype=np.float32
            ).astype(np.float64)
            if ci_direct_input:
                direct_ci = direct_ci + np.asarray(
                    ci_direct_res, dtype=np.float32
                ).astype(np.float64)
            if ci_reformed_path:
                pathway_income64 = np.where(
                    (b10_ci_reform_state & ci_reformed_pw)
                    | ((state == states.WI) & (not ci_direct_input)),
                    pathway_income64,
                    direct_ci,
                )
            else:
                _ci_mk_h_pw = (
                    person.get_holder("medicaid_ltss_countable_income_explicit_marker")
                    if "medicaid_ltss_countable_income_explicit_marker"
                    in person.simulation.tax_benefit_system.variables
                    else None
                )
                _ci_mk_in_pw = _ci_mk_h_pw is not None and (
                    period
                    in set(_ci_mk_h_pw.get_input_periods(branch_name=branch_name))
                )
                if _ci_mk_in_pw:
                    _ci_dir_mask_pw = np.asarray(
                        person(
                            "medicaid_ltss_countable_income_explicit_marker", period
                        ),
                        dtype=bool,
                    )
                else:
                    _ci_dir_mask_pw = (pathway_income64 == 0.0) & (direct_ci > 0.0)
                pathway_income64 = np.where(
                    (ci_override < 0) & _ci_dir_mask_pw,
                    direct_ci,
                    pathway_income64,
                )
        from policyengine_us.tools.ltss_mn_inputs import (
            compute_ltss_month_age,
            receives_ssi_for_period,
        )

        # Rhode Island 210-RICR-50-00-6 § 6.4(C)(2)-(3) restricts the EAD /
        # LTSS medically needy adult pathways to adults age 19+ (children under
        # age 19 are evaluated under MACC child pathways per 210-RICR-40-00-3).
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
        ssi_aged_thr_top = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        b9_monthly_elder_ok = ltss_age_supplied & (b9_elder_age >= ssi_aged_thr_top)
        mo_blind_disq_top = (state == states.MO) & np.asarray(
            person("mo_medicaid_ltss_blind_route_disqualified", period), dtype=bool
        )
        b9_need_computed = (
            (b9_state & ~abd_row_explicit)
            | ((state == states.MO) & (ltss_month_age < 18))
            | mo_blind_disq_top
        )
        mn_smrt_certified = (state == states.MN) & np.asarray(
            person("mn_medicaid_ltss_has_ssa_or_smrt_disability_certification", period),
            dtype=bool,
        )
        dc_1619b_top = (state == states.DC) & np.asarray(
            person("medicaid_ltss_has_section_1619b_ssi_status", period), dtype=bool
        )
        if np.any(b9_need_computed):
            b9_elder_ok = where(
                ltss_age_supplied,
                b9_elder_age >= ssi_aged_thr_top,
                person("is_ssi_aged", period.this_year),
            )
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
                if np.any(ge_mk_sga):
                    ge_use_dir = ge_mk_sga
                else:
                    ge_use_dir = np.ones(person.count, dtype=bool)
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
            # NC MA-2525 p. 3, KDHE § 2662: active Title II OASDI disability
            # (SSDI) establishes Medicaid disability for the period covered by
            # the entitlement (excluding months before a supplied entitlement
            # start year/month).
            ssdi_ent_yr = np.asarray(
                person("social_security_disability_entitlement_year", period.this_year),
                dtype=np.int64,
            )
            ssdi_ent_mo = np.asarray(
                person(
                    "social_security_disability_entitlement_month", period.this_year
                ),
                dtype=np.int64,
            )
            ssdi_entitled_in_period = (
                (ssdi_ent_yr <= 0)
                | (ssdi_ent_yr < period.start.year)
                | (
                    (ssdi_ent_yr == period.start.year)
                    & (ssdi_ent_mo <= period.start.month)
                )
            )
            b9_ssdi_disabled = (
                (
                    (state == states.RI)
                    | (state == states.MI)
                    | (state == states.WI)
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
                & ssdi_active_in_period(person, period)
                & ssdi_entitled_in_period
            )
            b9_computed_disabled = (
                b9_meets_dis & ~b9_engaged_in_sga
            ) | b9_ssdi_disabled
            if np.any(sga_row_explicit):
                b9_sga_override_disabled = (
                    b9_meets_dis
                    & ~np.asarray(
                        person("ssi_engaged_in_sga", period.this_year), dtype=bool
                    )
                ) | b9_ssdi_disabled
            else:
                b9_sga_override_disabled = b9_computed_disabled
            if np.any(ssi_dis_row_explicit):
                b9_ssi_dis_direct_val = np.asarray(
                    person("is_ssi_disabled", period.this_year), dtype=bool
                )
            else:
                b9_ssi_dis_direct_val = False
            b9_ssi_disabled = np.where(
                ssi_dis_row_explicit,
                b9_ssi_dis_direct_val,
                np.where(
                    sga_row_explicit,
                    b9_sga_override_disabled,
                    b9_computed_disabled,
                ),
            )
            meets_dis_h = (
                person.get_holder("meets_ssi_disability_criteria")
                if ri_sim_top is not None
                and "meets_ssi_disability_criteria"
                in ri_sim_top.tax_benefit_system.variables
                else None
            )
            meets_dis_direct = meets_dis_h is not None and (
                period.this_year
                in set(meets_dis_h.get_input_periods(branch_name=ri_bn_top))
            )
            meets_dis_row_explicit = np.full(person.count, meets_dis_direct, dtype=bool)
            if (
                meets_dis_direct
                and ri_sim_top is not None
                and isinstance(getattr(ri_sim_top, "situation_input", None), dict)
            ):
                _pids_md = list(getattr(person, "ids", ()))
                _sit_p_md = ri_sim_top.situation_input.get("people", {})
                if isinstance(_sit_p_md, dict) and len(_pids_md) == person.count:
                    _yr_s = str(period.this_year)
                    _row_md = np.zeros(person.count, dtype=bool)
                    for _i_md, _pid_md in enumerate(_pids_md):
                        _pdata_md = _sit_p_md.get(_pid_md, {})
                        if isinstance(_pdata_md, dict) and isinstance(
                            _pdata_md.get("meets_ssi_disability_criteria"), dict
                        ):
                            if _yr_s in _pdata_md["meets_ssi_disability_criteria"]:
                                _row_md[_i_md] = True
                    if np.any(_row_md):
                        meets_dis_row_explicit = _row_md
            # Approved Missouri State Plan § G (SPA MO-23-0030 p. 9/12) &
            # § D.5 (p. 8): blindness categorical eligibility applies only at
            # age 18+ AND requires that the applicant (1) does not have parents
            # living in Missouri or a sighted spouse who can provide support and
            # (2) does not publicly solicit alms; aged eligibility requires age
            # 65+; under age 18, disability is the sole MO ABD basis.
            mo_blind_disq = np.asarray(
                person("mo_medicaid_ltss_blind_route_disqualified", period),
                dtype=bool,
            )
            b9_blind_ok = where(
                state == states.MO,
                b9_is_blind_yr & (ltss_month_age >= 18) & (~mo_blind_disq),
                b9_is_blind_yr,
            )
            mo_under18_blind_only = (
                (state == states.MO)
                & (~b9_elder_ok)
                & (~b9_ssi_disabled)
                & (
                    (
                        (ltss_month_age < 18)
                        & (
                            b9_is_blind_yr
                            | ssi_dis_row_explicit
                            | meets_dis_row_explicit
                        )
                    )
                    | mo_blind_disq
                )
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
                | mn_smrt_certified
                | dc_1619b_top,
                aged_blind_disabled,
            )
        # 42 CFR § 435.541(b)(1)(i): active Title II OASDI disability (SSDI)
        # establishes Medicaid disability in LA, WV, and MD without requiring
        # a redundant raw meets_ssi_disability_criteria flag.
        b10_ssdi_state = (
            (state == states.LA) | (state == states.WV) | (state == states.MD)
        )
        if np.any(b10_ssdi_state):
            b9_effective_abd = b9_effective_abd | (
                b10_ssdi_state
                & (person("social_security_disability", period.this_year) > 0)
            )
        ri_unmodeled_minor = (state == states.RI) & (ltss_month_age < 19)
        # Virginia Families & Children institutional group (DMAS M1460.200,
        # M0330.501, & M0310.105): non-ABD children under age 18 qualify in
        # both NF and ICF/IID with no resource test; unmarried non-ABD
        # individuals ages 18-20 qualify ONLY in an ICF/IID or qualifying
        # foster care / adoption assistance (NOT ordinary NF on age alone)
        # with a $1,000 resource limit.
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
            la_bh = person.get_holder("birth_year") if "birth_year" in la_vars else None
            la_by_in_ps = sorted(
                (
                    kp
                    for kp in (
                        la_bh.get_input_periods(branch_name=la_bn)
                        if la_bh is not None
                        else ()
                    )
                    if kp.start <= period.this_year.start
                ),
                key=lambda kp: kp.start,
                reverse=True,
            )
            la_by_mk_h = (
                person.get_holder("medicaid_ltss_birth_year_explicit_marker")
                if "medicaid_ltss_birth_year_explicit_marker" in la_vars
                else None
            )
            la_by_row_exp = np.zeros(person.count, dtype=bool)
            la_by_val = np.zeros(person.count, dtype=np.int64)
            for _kp_by in la_by_in_ps:
                _arr_by = (
                    la_bh.get_array(_kp_by, branch_name=la_bn)
                    if la_bh is not None
                    else None
                )
                if _arr_by is None:
                    continue
                _arr_by_i = np.asarray(_arr_by, dtype=np.int64)
                _mk_by = (
                    la_by_mk_h.get_array(_kp_by, branch_name=la_bn)
                    if la_by_mk_h is not None
                    else None
                )
                if _mk_by is not None:
                    _row_m = np.asarray(_mk_by, dtype=bool)
                elif _kp_by == period.this_year:
                    _row_m = np.asarray(
                        person("medicaid_ltss_birth_year_explicit_marker", _kp_by),
                        dtype=bool,
                    )
                    if not np.any(_row_m):
                        _row_m = _arr_by_i > 0
                else:
                    _row_m = _arr_by_i > 0
                _take_by = (~la_by_row_exp) & _row_m & (_arr_by_i > 0)
                if np.any(_take_by):
                    la_by_val = np.where(_take_by, _arr_by_i, la_by_val)
                    la_by_row_exp = la_by_row_exp | _take_by
            la_by_in = False
            if np.any(la_by_row_exp):
                la_by_in = True
            la_bm = np.asarray(birth_month, dtype=np.int64)
            la_bd = np.asarray(birth_day, dtype=np.int64)
            if "birth_month" in la_vars:
                la_bm_raw = np.asarray(
                    person("birth_month", period.this_year), dtype=np.int64
                )
                la_bm = np.where(la_bm_raw > 0, la_bm_raw, la_bm)
            # Batch 10 R36/R37 P1 #3: Reuse historical birth_month / birth_day
            # inputs (e.g. stored in 2025) BEFORE evaluating the age-18 boundary
            # so historical month/day informs exact monthly_age == 18 while
            # explicit July monthly_age retains precedence.
            for _bm_vn in ("social_security_birth_month", "birth_month"):
                if np.all(la_bm > 0):
                    break
                _bm_h = person.get_holder(_bm_vn) if _bm_vn in la_vars else None
                if _bm_h is None:
                    continue
                for _kp_bm in sorted(
                    (
                        kp
                        for kp in _bm_h.get_input_periods(branch_name=la_bn)
                        if kp.start <= period.this_year.start
                    ),
                    key=lambda kp: kp.start,
                    reverse=True,
                ):
                    _a_bm = _bm_h.get_array(_kp_bm, branch_name=la_bn)
                    if _a_bm is not None:
                        _a_bm_i = np.asarray(_a_bm, dtype=np.int64)
                        la_bm = np.where((la_bm == 0) & (_a_bm_i > 0), _a_bm_i, la_bm)
            if not np.all(la_bd > 0) and "social_security_birth_day" in la_vars:
                _bd_h = person.get_holder("social_security_birth_day")
                if _bd_h is not None:
                    for _kp_bd in sorted(
                        (
                            kp
                            for kp in _bd_h.get_input_periods(branch_name=la_bn)
                            if kp.start <= period.this_year.start
                        ),
                        key=lambda kp: kp.start,
                        reverse=True,
                    ):
                        _a_bd = _bd_h.get_array(_kp_bd, branch_name=la_bn)
                        if _a_bd is not None:
                            _a_bd_i = np.asarray(_a_bd, dtype=np.int64)
                            la_bd = np.where(
                                (la_bd == 0) & (_a_bd_i > 0), _a_bd_i, la_bd
                            )
            la_born_first_of_cur_month = (la_bm == cur_month) & (la_bd == 1)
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
                        (la_bm == 0)
                        | (la_bm > cur_month)
                        | ((la_bm == cur_month) & ~la_born_first_of_cur_month)
                    )
                )
                | (
                    la_frac_18
                    & (
                        (la_bm == 0)
                        | ((la_bm == cur_month) & ~la_born_first_of_cur_month)
                    )
                )
            )
            if la_by_in:
                la_by = la_by_val
                la_yr_age = period.start.year - la_by
                la_by_in_18 = la_yr_age == 18
                la_by_minor = (la_yr_age < 18) | (
                    la_by_in_18
                    & (
                        (la_bm == 0)
                        | (la_bm > cur_month)
                        | ((la_bm == cur_month) & ~la_born_first_of_cur_month)
                    )
                )
                la_minor_age = np.where(
                    (~la_ma_explicit) & la_by_row_exp & (la_by > 0),
                    la_by_minor,
                    la_minor_age,
                )
            la_hosp_minor_exempt = ltss_is_hospital_inpatient_at(
                person, period, parameters
            )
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
            ltss_is_hospital_inpatient_at(person, period, parameters)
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
        ma_ssi_cat = np.zeros_like(aged_blind_disabled, dtype=bool)
        if np.any(state == states.MA):
            from policyengine_us.tools.ltss_mn_inputs import (
                ma_verified_ssi_and_eaedc_flags,
            )

            ma_pw_sim = getattr(person, "simulation", None)
            ma_pw_bn = (
                getattr(ma_pw_sim, "branch_name", "default")
                if ma_pw_sim is not None
                else "default"
            )
            ma_v_ssi, ma_v_eaedc = ma_verified_ssi_and_eaedc_flags(
                person, period, branch_name=ma_pw_bn
            )
            # 130 CMR 519.002(B) & (D): SSI recipients qualify automatically;
            # EAEDC confers automatic institutional categorical eligibility only
            # at age 65+ (and never by attributing a multi-person SPM-unit grant
            # to non-recipient household members).
            ma_ssi_cat = (state == states.MA) & (
                ma_v_ssi | (ma_v_eaedc & (ltss_month_age >= 65))
            )
        ma_non_abd_categorical = (state == states.MA) & (
            (ltss_month_age < 21)
            | (person("is_pregnant", period.this_year) & (ltss_month_age < 65))
            | ma_ssi_cat
        )
        # M.G.L. c. 118E § 25 (statute-first; conflict
        # us-ma:medicaid-ltss-separation-month-parental-deeming): for a child
        # under age 18 who does not live with his or her parents (including in
        # the calendar month of institutional separation), only income and
        # assets actually contributed by the parent are counted, overriding
        # 130 CMR 520.002(B)(3)'s separation-month parental deeming rule.
        ma_unmodeled_entry_month_minor = np.zeros_like(aged_blind_disabled, dtype=bool)
        # MO CMS SHO 25-001 Q16 (p. 24) & Approved § 209(b) SPA MO-23-0030
        # (p. 10): an active 12-month Continuous Eligibility for Children (CEC)
        # window preserves Missouri institutional categorical coverage even if
        # disability status changes mid-window (Batch 13 R16 P1 #10).
        mo_cec_categorical = np.zeros_like(aged_blind_disabled, dtype=bool)
        if np.any((state == states.MO) & institutional & (~b9_effective_abd)):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                mo_child_has_active_cec,
            )

            mo_cec_categorical = (
                (state == states.MO)
                & institutional
                & mo_child_has_active_cec(person, period, parameters)
            )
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
            (
                b9_effective_abd
                | va_fc_under_21
                | ma_non_abd_categorical
                | mo_cec_categorical
            )
            & (
                (assistance_unit_size == 1)
                | (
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
        va_unmodeled_mn_icf_iid = (state == states.VA) & person(
            "va_medicaid_ltss_is_icf_iid", period
        )
        ri_mn_below_floor = np.zeros_like(medically_needy_modeled_setting, dtype=bool)
        if np.any(
            medically_needy_modeled_setting
            & (state == states.RI)
            & (np.round(pathway_income64, 9) > np.round(sil_exact64, 9))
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
            ri_sim_w = getattr(person, "simulation", None)
            ri_bn_w = getattr(ri_sim_w, "branch_name", "default")
            from policyengine_us.tools.ltss_mn_inputs import (
                _is_reformed_in_tbs as _ri_is_ref_in_tbs,
                compute_medicaid_ltss_gross_earned_effective64 as _ri_ge_eff64_fn,
            )

            ri_ge_eff64, ri_ge_is_ref = _ri_ge_eff64_fn(
                person, period, parameters, branch_name=ri_bn_w
            )
            ri_qit_e_h = (
                person.get_holder("medicaid_ltss_qit_adjusted_earned_income")
                if ri_sim_w is not None
                else None
            )
            ri_qit_e_direct = ri_qit_e_h is not None and period in (
                set(ri_qit_e_h.get_input_periods(branch_name=ri_bn_w))
                & set(ri_qit_e_h.get_known_periods(branch_name=ri_bn_w))
            )
            ri_qit_e_ref = (
                _ri_is_ref_in_tbs(
                    ri_sim_w.tax_benefit_system,
                    "medicaid_ltss_qit_adjusted_earned_income",
                    period,
                )
                if ri_sim_w is not None
                else False
            )
            ri_qit_u_ref = (
                _ri_is_ref_in_tbs(
                    ri_sim_w.tax_benefit_system,
                    "medicaid_ltss_qit_adjusted_unearned_income",
                    period,
                )
                if ri_sim_w is not None
                else False
            )
            ri_gu_ref = (
                _ri_is_ref_in_tbs(
                    ri_sim_w.tax_benefit_system,
                    "medicaid_ltss_gross_unearned_income",
                    period,
                )
                if ri_sim_w is not None
                else False
            )
            ri_qit_u_h = (
                person.get_holder("medicaid_ltss_qit_adjusted_unearned_income")
                if ri_sim_w is not None
                else None
            )
            ri_qit_u_direct = ri_qit_u_h is not None and period in (
                set(ri_qit_u_h.get_input_periods(branch_name=ri_bn_w))
                & set(ri_qit_u_h.get_known_periods(branch_name=ri_bn_w))
            )
            ri_rep_u_res = np.where(
                ri_gu_ov_on,
                person(
                    "medicaid_ltss_gross_unearned_income_precision_residual", period
                ),
                np.where(
                    ri_gu_ref or ri_qit_u_ref or ri_qit_u_direct,
                    0.0,
                    person(
                        "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                        period,
                    ),
                ),
            )
            ri_rep_e_res = np.where(
                ri_ge_ov_on,
                person("medicaid_ltss_gross_earned_income_precision_residual", period),
                np.where(
                    ri_ge_is_ref or ri_qit_e_ref or ri_qit_e_direct,
                    0.0,
                    person(
                        "medicaid_ltss_reported_gross_earned_income_precision_residual",
                        period,
                    ),
                ),
            )
            ri_unearned_gross = np.maximum(
                _ri_with_res64(
                    person("medicaid_ltss_qit_adjusted_unearned_income", period),
                    ri_rep_u_res,
                ),
                0.0,
            )
            ri_earned = np.where(
                ri_ge_is_ref & (not ri_qit_e_direct) & (not ri_qit_e_ref),
                np.maximum(ri_ge_eff64, 0.0),
                np.maximum(
                    _ri_with_res64(
                        person("medicaid_ltss_qit_adjusted_earned_income", period),
                        ri_rep_e_res,
                    ),
                    0.0,
                ),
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
            if ri_direct_holder_override and (not ri_ci_inact):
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
                np.round(ri_ssi_ci, 6) <= np.round(sil_exact64, 6)
            )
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
            _md_csra_bn = (
                getattr(md_csra_sim, "branch_name", "default")
                if md_csra_sim is not None
                else "default"
            )
            _md_csra_dir_any = (
                md_csra_h is not None
                and md_csra_sim is not None
                and period in set(md_csra_h.get_input_periods(branch_name=_md_csra_bn))
            )
            _md_csra_row_exp = np.full(person.count, _md_csra_dir_any, dtype=bool)
            if _md_csra_dir_any and md_csra_sim is not None:
                _md_mk_h = (
                    person.get_holder("medicaid_ltss_csra_explicit_marker")
                    if "medicaid_ltss_csra_explicit_marker"
                    in md_csra_sim.tax_benefit_system.variables
                    else None
                )
                if _md_mk_h is not None and period in _md_mk_h.get_input_periods(
                    branch_name=_md_csra_bn
                ):
                    _md_csra_row_exp = np.asarray(
                        person("medicaid_ltss_csra_explicit_marker", period),
                        dtype=bool,
                    )
                    if not np.all(_md_csra_row_exp):
                        _mcv_m = md_csra_sim.tax_benefit_system.variables.get(
                            "medicaid_ltss_csra"
                        )
                        _mcfn_m = (
                            _mcv_m.get_formula(period) if _mcv_m is not None else None
                        )
                        _mc_has_calc = _mcv_m is not None and (
                            _mcfn_m is not None
                            or getattr(_mcv_m, "adds", None) is not None
                            or getattr(_mcv_m, "subtracts", None) is not None
                        )
                        if _mc_has_calc:
                            _mc_def = getattr(_mcv_m, "default_value", 0.0)
                            _mc_inact = (
                                getattr(_mcv_m, "is_neutralized", False)
                                or (
                                    getattr(_mcv_m, "end", None) is not None
                                    and str(getattr(_mcv_m, "end")) < str(period.start)
                                )
                                or is_var_inactive(
                                    person, parameters, period, "medicaid_ltss_csra"
                                )
                            )
                            if _mc_inact:
                                _mc_calc = np.full(
                                    person.count, _mc_def, dtype=np.float32
                                )
                            else:
                                _mc_df_m = None
                                _mc_df_n = getattr(_mcv_m, "defined_for", None)
                                if _mc_df_n is not None:
                                    _mc_df_raw = np.asarray(
                                        md_csra_sim.calculate(
                                            _mc_df_n, period, map_to="person"
                                        )
                                    )
                                    _mc_df_m = (
                                        _mc_df_raw.astype(bool)
                                        if _mc_df_raw.dtype == bool
                                        else (_mc_df_raw > 0)
                                    )
                                if _mc_df_m is not None and not np.any(_mc_df_m):
                                    _mc_calc = np.full(
                                        person.count, _mc_def, dtype=np.float32
                                    )
                                else:
                                    _mc_raw = md_csra_sim._run_formula(
                                        _mcv_m, person, period
                                    )
                                    _mc_calc = np.broadcast_to(
                                        np.asarray(
                                            _mc_def if _mc_raw is None else _mc_raw,
                                            dtype=np.float32,
                                        ),
                                        (person.count,),
                                    )
                                    if _mc_df_m is not None:
                                        _mc_calc = np.where(
                                            _mc_df_m, _mc_calc, _mc_def
                                        ).astype(np.float32)
                            md_csra_f32 = np.where(
                                _md_csra_row_exp, md_csra_f32, _mc_calc
                            ).astype(np.float32)
                            md_csra_res = np.where(
                                _md_csra_row_exp,
                                md_csra_res,
                                np.zeros_like(md_csra_res),
                            ).astype(np.float32)
            md_direct_csra = (
                person("medicaid_ltss_csra_override", period) >= 0
            ) | _md_csra_row_exp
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
        # North Carolina (10A NCAC 23E .0203; MA-2252 & MA-2270) and Nebraska
        # (477 NAC ch. 25 §§ 002-003; NE DHHS 477-000-012) have no 300% special
        # income cap; all modeled institutional applicants route directly to
        # INSTITUTIONAL_MEDICALLY_NEEDY (testing both categorical 100% FPL ABD
        # and monthly medically needy spenddown inside income eligibility).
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
        vt_eff_sp_lim64 = sil_exact64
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
                sil_exact64,
            )
        pathway_income64 = vt_eff_pw_inc64
        sil_exact64 = vt_eff_sp_lim64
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
                                    _use_agk = np.ones(person.count, dtype=bool)
                                    if np.any(_mkak):
                                        _use_agk = _mkak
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
                        from policyengine_us.tools.ltss_mn_inputs import (
                            CARRY_FORWARD_VAR_BITS as _NH_PW_CF_BITS,
                            CARRY_SYNTH_BITMASK_VAR as _NH_PW_CF_VAR,
                        )

                        _nh_pw_bm = np.asarray(
                            person(_NH_PW_CF_VAR, _kp), dtype=np.int64
                        )
                        _nh_pw_u_synth = (
                            _nh_pw_bm
                            & _NH_PW_CF_BITS[
                                "medicaid_ltss_reported_gross_unearned_income"
                            ]
                        ) != 0
                        _nh_pw_e_synth = (
                            _nh_pw_bm
                            & _NH_PW_CF_BITS[
                                "medicaid_ltss_reported_gross_earned_income"
                            ]
                        ) != 0
                        _ku_exp = ((_ru != -1.0) & (~_nh_pw_u_synth)) | (_gu_ov >= 0.0)
                        _ke_exp = ((_re != -1.0) & (~_nh_pw_e_synth)) | (_ge_ov >= 0.0)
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
        eff_sil_exact64 = sil_exact64
        under_special_cap = np.where(
            strict_lt_cap_state,
            np.round(eff_pathway_income64, 9) < np.round(eff_sil_exact64, 9),
            np.round(eff_pathway_income64, 9) <= np.round(eff_sil_exact64, 9),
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
            & (b9_effective_abd | ma_non_abd_categorical | mo_cec_categorical)
            & ~va_unmodeled_mn_icf_iid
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
