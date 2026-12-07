from policyengine_us.model_api import *


class medicaid_ltss_mmmna(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS minimum monthly maintenance needs allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Calculates the community spouse minimum monthly maintenance needs "
        "allowance standard for the modeled states. Texas (TX Appendix XXXI; "
        "MEPD J-7200), Georgia (GA DHS Medicaid Policy Manual § 2554 and "
        "Appendix A1 Chart A1.10), New Mexico (Approved New Mexico "
        "Medicaid State Plan Attachment 2.6-A, Page 4b, TN 00-10, approved "
        "Dec. 14, 2000, eff. July 1, 2000, published at State Plan PDF "
        "p. 102, electing the federal maximum permitted under 42 USC "
        "1396r-5(d)(3)(A) and (C) with no superseding CMS-approved SPA; "
        "see us-nm:medicaid-ltss-mmmna-flat-max-vs-shelter-formula for the "
        "divergent shelter formula in N.M. Admin. Code § 8.200.510.12), "
        "Louisiana (Approved LA State Plan Attachment 2.6-A p. 4b & Manual "
        "Z-800), and West Virginia (Approved WV State Plan Attachment 2.6-A "
        "p. 5a, TN 90-8, governing over WV IMM § 24.7.3.A.2 per "
        "us-wv:medicaid-ltss-mmmna-state-plan-maximum-vs-manual-shelter-formula) "
        "pay the federal maximum as a flat spousal allowance. "
        "Delaware, New Jersey (N.J.A.C. 10:71-5.7(c); DMAHS "
        "Medicaid Communication No. 26-05), Florida (Fla. Admin. Code Ann. "
        "R. 65A-1.716(5)(c)2-5), Colorado (10 CCR 2505-10 § 8.100.7.Q), "
        "Ohio (Ohio Admin. Code 5160:1-6-01.1 and 5160:1-6-07(I)(4)), "
        "Oregon (OAR 461-160-0620(3)(d)(A)), Alabama (42 USC "
        "1396r-5(d)(3)-(4); Ala. Admin. Code r. 560-X-25-.16(7)), Indiana "
        "(405 IAC 2-3-17(b)(2), following exact federal arithmetic rather "
        "than FSSA's rounded table figures), Idaho (IDAPA "
        "16.03.05.725.01-.02, using the SNAP utility allowance reduced for "
        "utilities already included in condo or co-op fees; Idaho rounds "
        "only the later spousal income allocation after subtracting spouse "
        "income), Arizona (A.A.C. R9-28-410(C)(4), following exact "
        "federal arithmetic rather than rounded manual shelter figures), "
        "Tennessee (Tenn. Comp. R. & Regs. 1200-13-20-.08(5)(m)3, "
        "formerly (l)3), South Dakota (S.D. Admin. R. 67:46:07:12; "
        "federal 42 USC 1396r-5(d)(3)(C) cap of $4,066.50 governs from "
        "January 1, 2026 and is codified in 52 SDR 125 effective July 1, "
        "2026), Maryland (COMAR 10.09.24.10D(2)(d) & .10-1C(5)-(7), "
        "following exact federal shelter-formula arithmetic), North Carolina "
        "(10A NCAC 23E .0203 & MA-2270, following exact federal arithmetic "
        "per us-nc:medicaid-ltss-mmmna-rounding), Kansas (K.A.R. 129-6-106 "
        "& 129-6-107), Nebraska (477 NAC ch. 25 § 003.02(A), following "
        "exact federal arithmetic & federal cap per "
        "us-ne:medicaid-ltss-mmmna-rounding-and-cap), Utah (Utah Admin. "
        "Code R414-304-11(12) & Medicaid Policy Manual 463-1 & Table II-A, "
        "following exact federal statutory shelter standard $811.50 per "
        "us-ut:medicaid-ltss-mmmna-shelter-standard-rounding), Montana "
        "(ARM 37.82.1320(9) & ABD 013, following exact federal statutory "
        "unrounded arithmetic $811.50/$4,066.50 per "
        "us-mt:medicaid-ltss-mmmna-rounding), and North Dakota (N.D. "
        "Admin. Code § 75-02-02.1-40(1)(b)(3) & 510-05-85-40, following "
        "controlling federal excess-shelter formula up to $4,066.50 under "
        "42 U.S.C. § 1396r-5(d)(3)-(4) per "
        "us-nd:medicaid-ltss-mmmna-excess-shelter-omission) "
        "use the federal statutory arithmetic (150% FPL minimum and 30% "
        "shelter threshold under 42 USC 1396r-5(d)(3)-(4); Ohio follows the "
        "federal statutory minimum on actual qualifying shelter expenses "
        "rather than rounding shelter down to whole dollars), "
        "while Washington uses its published state standards under WAC "
        "182-513-1385(2). The allowance adds allowable community-spouse "
        "shelter expenses above the shelter threshold to the minimum in "
        "effect for the month (adjusted each July 1), capped at the federal "
        "maximum (adjusted each January 1) (DSSM 20910.4 "
        "through 20910.6; WAC 182-513-1385(3)(a) and (4)). In most modeled "
        "states it is a post-eligibility spousal protection standard not read "
        "by the eligibility screen; Maryland uniquely applies its "
        "available-income deduction (including CSMA derived from MMMNA under "
        "COMAR 10.09.24.10D(2)(d), .10D(6), and .10-1C(5)-(7)) during "
        "institutional income "
        "eligibility determination. Texas "
        "Appendix XXXI labels this $4,066.50 figure the minimum monthly "
        "maintenance needs allowance, but it equals the federal maximum. "
        "Washington's published minimum and shelter threshold are $2,644 "
        "and $794 through June 2026, then $2,705 and $812 from July 2026. "
        "These published standards are used even where they differ from "
        "the unrounded federal arithmetic: January 2026 shelter expenses "
        "of $1,000 produce $2,850, rather than $2,850.625. The federal "
        "maximum projects forward under 42 USC 1396r-5(g), while the "
        "federal minimum and Washington's published standards hold their "
        "latest values, so projected years can raise only the maximum."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#d",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib05282025.pdf#page=2",
        "https://www.medicaid.gov/sites/default/files/2026-04/cib04272026.pdf#page=2",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/j-7200-spousal-co-payment",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=69",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1385",
        "https://www.hca.wa.gov/assets/free-or-low-cost/income-standards-20260101.pdf#page=3",
        "https://www.hca.wa.gov/assets/free-or-low-cost/income-standards-20260701.pdf#page=3",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-5-7",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10-1",
        "https://www.nj.gov/humanservices/dmahs/documents/providers-stakeholders/resources/medicaid/2026/26-05_Community_Spousal_Maintenance_Updates.pdf#page=1",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://hcpf.colorado.gov/sites/hcpf/files/HCPF%20OM%2025-073%202026%20Social%20Security%20Cost%20of%20Living%20Adjustments.pdf#page=5",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-07",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0620",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2554/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a1/2026-abd-limits/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-17",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=50",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.hsd.state.nm.us/wp-content/uploads/State-Plan-Pages-searchable-031121.pdf#page=102",
        "https://www.srca.nm.gov/nmac-home/new-mexico-register/volume-xxxvii-issue-16/adopted-rules-issue-16/",
        "https://sdlegislature.gov/Rules/Administrative/67:46:07:12",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.560",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=29",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
        "https://www.law.cornell.edu/regulations/kentucky/907-KAR-20-035",
        "https://humanservices.arkansas.gov/rules/medical-services-policy-manual/",
        "https://bms.wv.gov/media/34766/download?inline=#page=3",
        "https://www.law.cornell.edu/regulations/north-carolina/10A-N-C-Admin-Code-23E-0203",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-106",
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-26-SS-004",
        "https://adminrules.utah.gov/public/rule/R414-304/Current%20Rules",
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5dbc92d/sections/51412279-a69f-4dc7-b844-04f3c867bc56",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        pathway = person("medicaid_ltss_financial_pathway", period)
        pathways = pathway.possible_values
        has_community_spouse = person("medicaid_ltss_has_community_spouse", period)
        shelter_expenses = person(
            "medicaid_ltss_community_spouse_shelter_expenses",
            period,
        )

        # Candidate: us-ut:medicaid-ltss-mmmna-shelter-standard-rounding
        # Candidate: us-mt:medicaid-ltss-mmmna-rounding
        # Candidate: us-nd:medicaid-ltss-mmmna-excess-shelter-omission
        # Candidate: us-ma:medicaid-ltss-mmmna-unindexed-regulation
        # Candidate: us-mo:medicaid-ltss-mmmna-appendix-b-stale-and-rounded
        minimum = select(
            [state == states.WA, state == states.WI],
            [p.wa.mmmna.minimum, p.wi.mmmna.base],
            default=p.federal.mmmna.minimum,
        )
        shelter_threshold = select(
            [state == states.WA, state == states.WI],
            [p.wa.mmmna.shelter_threshold, p.wi.mmmna.shelter_base],
            default=p.federal.mmmna.minimum * p.federal.mmmna.shelter_threshold_rate,
        )
        excess_shelter_expenses = max_(shelter_expenses - shelter_threshold, 0)
        formula_mmmna = min_(
            minimum + excess_shelter_expenses,
            p.federal.mmmna.maximum,
        )
        mmmna = where(
            (state == states.TX)
            | (state == states.GA)
            | (state == states.NM)
            | (state == states.AK)
            | (state == states.MS)
            | (state == states.OK)
            | (state == states.IA)
            | (state == states.NV)
            | (state == states.SC)
            | (state == states.WY)
            | (state == states.LA)
            | (state == states.WV)
            | (state == states.IL)
            | (state == states.HI)
            | (state == states.CA)
            | (state == states.NY),
            p.federal.mmmna.maximum,
            formula_mmmna,
        )
        modeled_mmmna = where(
            (pathway != pathways.UNMODELED) & has_community_spouse,
            mmmna,
            0,
        )
        mmmna_ov = person("medicaid_ltss_mmmna_override", period)
        return where(mmmna_ov >= 0, mmmna_ov, modeled_mmmna)
