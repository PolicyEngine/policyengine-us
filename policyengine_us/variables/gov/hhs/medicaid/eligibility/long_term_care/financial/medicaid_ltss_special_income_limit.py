from policyengine_us.model_api import *


class medicaid_ltss_special_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS special income limit"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Special income limit for the applicant's modeled state and "
        "assistance unit, derived from the Supplemental Security Income "
        "federal benefit rate. Texas applies 300% of the individual rate, "
        "and twice that for a couple (1 TAC 358.433). Delaware applies 250% "
        "of the individual or couple rate (DSSM 20100.2.2). Washington "
        "(WAC 182-513-1100), New Jersey (N.J.A.C. 10:71-5.6(c)5 Table B "
        "Row V), Florida (Fla. Admin. Code Ann. R. 65A-1.716(5)(b)), "
        "Colorado (10 CCR 2505-10 § 8.100.7.A), Ohio (Ohio Admin. Code "
        "5160:1-6-03.1(B)), Oregon (OAR 461-155-0250(2)), Alabama "
        "(Ala. Admin. Code r. 560-X-25-.10(1)), Georgia (GA DHS Medicaid "
        "Policy Manual § 2510 and Appendix A1 Chart A1.2), Indiana "
        "(405 IAC 2-1.1-5(g)), Idaho (IDAPA 16.03.05.720.02), Arizona "
        "(A.R.S. § 36-2934(A)(4); A.A.C. R9-28-408(D)), Tennessee (Tenn. "
        "Comp. R. & Regs. 1200-13-20-.08(5)(c) and (e)), New Mexico "
        "(N.M. Admin. Code § 8.281.500.17; Approved State Plan p. 152), "
        "South Dakota (S.D. Admin. R. 67:46:04:14), Alaska (Alaska Stat. "
        "§ 47.07.020(b)(6); 7 AAC 100.502(a)(4)), Mississippi (23 "
        "Miss. Admin. Code Pt. 105, R. 7.4), Oklahoma (OAC 317:35-19-21), "
        "Kentucky (907 KAR 20:005 § 1(3)(c)1), Arkansas (Arkansas Medicaid "
        "State Plan § D; MS E-502 / H-111), Iowa (441 IAC 75.6(4)(b)), "
        "Nevada (NV MAM F-110.1), South Carolina (S.C. Code Regs. "
        "126-365(H); SC MPPM 304.19), Wyoming (WY EOM Table 1A; POL "
        "M1001A/M1001D), Virginia (DMAS M1460.611; M00 Income Charts p. 17), "
        "Pennsylvania (55 Pa. Code § 181.11(b)(2); PA LTC Handbook "
        "468.21 & 468 Appendix A), and Kansas (K.A.R. 129-6-54(d)(1) and "
        "129-6-103(a)(13)) "
        "apply 300% of the individual rate; couples in those states and "
        "all other states are unmodeled and receive zero."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.1005",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-358-433",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=1",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1100",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-5-6",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.1",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-155-0250",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.10",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=47",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-408",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:14",
        "https://www.akleg.gov/basis/statutes.asp?media=print&secStart=47.07.020&secEnd=47.07.020",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=26",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
        "https://www.law.cornell.edu/regulations/kentucky/907-KAR-20-005",
        "https://humanservices.arkansas.gov/rules/medical-services-policy-manual/",
        "https://www.legis.iowa.gov/docs/iac/chapter/09-02-2026.441.75.pdf",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/B-300_MAABD_MEDICAL_CATEGORIES_Mar_17.pdf#page=12",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/mam/f-100-long-term-care-services-ada-8.2025.pdf",
        "https://msp.scdhhs.gov/mppm/",
        "https://sites.google.com/wyo.gov/ecom/tables/table1a",
        "https://www.dmas.virginia.gov/media/6482/m14-long-term-care.pdf",
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/055/chapter181/s181.11.html&d=reduce",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-54",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-103",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        fbr = parameters(period).gov.ssa.ssi.amount
        state = person.household("state_code", period)
        states = state.possible_values
        assistance_unit_size = person("medicaid_ltss_assistance_unit_size", period)
        texas_individual_limit = p.tx.special_income_limit.rate * fbr.individual

        return select(
            [
                (state == states.TX) & (assistance_unit_size == 1),
                (state == states.TX) & (assistance_unit_size == 2),
                (state == states.DE) & (assistance_unit_size == 1),
                (state == states.DE) & (assistance_unit_size == 2),
                (state == states.WA) & (assistance_unit_size == 1),
                (state == states.NJ) & (assistance_unit_size == 1),
                (state == states.FL) & (assistance_unit_size == 1),
                (state == states.CO) & (assistance_unit_size == 1),
                (state == states.OH) & (assistance_unit_size == 1),
                (state == states.OR) & (assistance_unit_size == 1),
                (state == states.AL) & (assistance_unit_size == 1),
                (state == states.GA) & (assistance_unit_size == 1),
                (state == states.IN) & (assistance_unit_size == 1),
                (state == states.ID) & (assistance_unit_size == 1),
                (state == states.AZ) & (assistance_unit_size == 1),
                (state == states.TN) & (assistance_unit_size == 1),
                (state == states.NM) & (assistance_unit_size == 1),
                (state == states.SD) & (assistance_unit_size == 1),
                (state == states.AK) & (assistance_unit_size == 1),
                (state == states.MS) & (assistance_unit_size == 1),
                (state == states.OK) & (assistance_unit_size == 1),
                (state == states.KY) & (assistance_unit_size == 1),
                (state == states.AR) & (assistance_unit_size == 1),
                (state == states.IA) & (assistance_unit_size == 1),
                (state == states.NV) & (assistance_unit_size == 1),
                (state == states.SC) & (assistance_unit_size == 1),
                (state == states.WY) & (assistance_unit_size == 1),
                (state == states.VA) & (assistance_unit_size == 1),
                (state == states.PA) & (assistance_unit_size == 1),
                (state == states.MI) & (assistance_unit_size == 1),
                (state == states.WI) & (assistance_unit_size == 1),
                (state == states.RI) & (assistance_unit_size == 1),
                (state == states.LA) & (assistance_unit_size == 1),
                (state == states.WV) & (assistance_unit_size == 1),
                (state == states.MD) & (assistance_unit_size == 1),
                (state == states.KS) & (assistance_unit_size == 1),
                (state == states.CT) & (assistance_unit_size == 1),
                (state == states.CT) & (assistance_unit_size == 2),
                (state == states.ME) & (assistance_unit_size == 1),
                (state == states.ME) & (assistance_unit_size == 2),
                (state == states.NH) & (assistance_unit_size == 1),
                (state == states.VT) & (assistance_unit_size == 1),
                (state == states.VT) & (assistance_unit_size == 2),
                (state == states.DC)
                & ((assistance_unit_size == 1) | (assistance_unit_size == 2)),
            ],
            [
                texas_individual_limit,
                texas_individual_limit * p.tx.special_income_limit.couple_multiplier,
                p.de.special_income_limit.rate * fbr.individual,
                p.de.special_income_limit.rate * fbr.couple,
                p.wa.special_income_limit.rate * fbr.individual,
                p.nj.special_income_limit.rate * fbr.individual,
                p.fl.special_income_limit.rate * fbr.individual,
                p.co.special_income_limit.rate * fbr.individual,
                p.oh.special_income_limit.rate * fbr.individual,
                getattr(p, "or").special_income_limit.rate * fbr.individual,
                p.al.special_income_limit.rate * fbr.individual,
                p.ga.special_income_limit.rate * fbr.individual,
                getattr(p, "in").special_income_limit.rate * fbr.individual,
                p.id.special_income_limit.rate * fbr.individual,
                p.az.special_income_limit.rate * fbr.individual,
                p.tn.special_income_limit.rate * fbr.individual,
                p.nm.special_income_limit.rate * fbr.individual,
                p.sd.special_income_limit.rate * fbr.individual,
                p.ak.special_income_limit.rate * fbr.individual,
                p.ms.special_income_limit.rate * fbr.individual,
                p.ok.special_income_limit.rate * fbr.individual,
                p.ky.special_income_limit.rate * fbr.individual,
                p.ar.special_income_limit.rate * fbr.individual,
                p.ia.special_income_limit.rate * fbr.individual,
                p.nv.special_income_limit.rate * fbr.individual,
                p.sc.special_income_limit.rate * fbr.individual,
                p.wy.special_income_limit.rate * fbr.individual,
                p.va.special_income_limit.rate * fbr.individual,
                p.pa.special_income_limit.rate * fbr.individual,
                p.mi.special_income_limit.rate * fbr.individual,
                p.wi.special_income_limit.rate * fbr.individual,
                p.ri.special_income_limit.rate * fbr.individual,
                p.la.special_income_limit.rate * fbr.individual,
                p.wv.special_income_limit.rate * fbr.individual,
                p.md.special_income_limit.rate * fbr.individual,
                p.ks.special_income_limit.rate * fbr.individual,
                p.ct.special_income_limit.rate * fbr.individual,
                p.ct.special_income_limit.rate * fbr.individual,
                p.me.special_income_limit.rate * fbr.individual,
                p.me.special_income_limit.rate * fbr.individual,
                p.nh.special_income_limit.rate * fbr.individual,
                p.vt.special_income_limit.rate * fbr.individual,
                p.vt.special_income_limit.rate * fbr.individual * 2,
                p.dc.special_income_limit.rate * fbr.individual,
            ],
            default=0,
        )
