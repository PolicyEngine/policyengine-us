from policyengine_us.model_api import *


class medicaid_ltss_csra_resources_awaiting_transfer(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS applicant-held CSRA resources awaiting transfer"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Countable resources still titled to the institutionalized spouse "
        "during a continuing eligibility month that represent the protected "
        "community spouse resource allowance awaiting transfer within an "
        "active statutory transfer window (New Jersey's 90-day or extended "
        "transfer period under N.J.A.C. 10:71-4.8(a)3; Florida's disregard "
        "prior to the first scheduled complete redetermination under DCF ESS "
        "§1640.0315; Colorado's transfer window before the next "
        "redetermination under 10 CCR 2505-10 § 8.100.7.M.3; Ohio's 12-month "
        "transfer period from initial approval under Ohio Admin. Code "
        "5160:1-6-04(E)(8); Oregon's 90-day transfer period with good-cause "
        "extensions under OAR 461-160-0580(3); Alabama's 12-month "
        "transfer period under Ala. Admin. Code r. 560-X-25-.16(12); "
        "Georgia's transfer period through the first annual review under "
        "GA DHS Medicaid Policy Manual § 2502 (which separately requires "
        "reassessment of new assets before the first annual review and a "
        "90-day grace period for qualifying assets received afterward, "
        "unmodeled here); Indiana's 90-day transfer period from approval "
        "notice with extensions for delays beyond the spouse's control "
        "under 42 USC 1396r-5(f)(1) and Indiana Medicaid PM § 2635.10.10.15 "
        "(limited to the CSRA less assets already owned by the community "
        "spouse); and Idaho's 60-day RTA protected transfer period from "
        "approval with prior written intent and extensions under IDAPA "
        "16.03.05.746-.748 (limited to the CSRA less assets already owned "
        "by the community spouse; untransferred assets count back to "
        "admission if the deadline is missed); Arizona's 12-month transfer "
        "period from initial eligibility approval (restarting after a "
        "break in institutionalization over 30 days) under A.A.C. "
        "R9-28-410(B)(1)(c)(ii); Tennessee's 12-month grace period from "
        "initial approval (requiring bilateral agreement) under Tenn. "
        "Comp. R. & Regs. 1200-13-20-.08(5)(n)5.(i) (formerly (m)5.(i)) "
        "and TennCare Resource Assessment Policy p. 5; and New Mexico's "
        "transfer window through the first periodic review (12 months) "
        "under N.M. Admin. Code § 8.281.500.15(B)(5); South Dakota's "
        "transfer window until redetermination or reapplication (which may "
        "occur earlier than an annual review) under "
        "S.D. Admin. R. 67:46:07:08; Alaska's transfer window until the "
        "date of the first redetermination under 7 AAC 100.506(c); and "
        "Mississippi's 90-day transfer period after written notice under "
        "23 Miss. Admin. Code Pt. 105, R. 7.2(D)(3) (subject to federal "
        "42 USC 1396r-5(f)(1) post-eligibility transfer protections; see "
        "us-ms:medicaid-ltss-hospital-pre-determination-transfer); Oklahoma's "
        "one-year transfer period for deemed minimum-CSRA top-ups under "
        "OAC 317:35-19-21(a)(3)(B) and federal prompt post-eligibility "
        "transfer window under 42 USC 1396r-5(f)(1); Kentucky's 6-month "
        "transfer period under 907 KAR 20:035 § 2(2)(d); Arkansas's "
        "12-month transfer period from notice of approval under AR DHS MS "
        "H-210; Iowa's 90-day transfer period from initial approval (subject "
        "to good-faith inability-to-transfer extensions) under 441 IAC "
        "75.82(4)(a)(2); Nevada's 30-day notice transfer period (with "
        "documented good-cause extensions) under NV MAM F-115.2.6 (p. 8); "
        "and South "
        "Carolina's 30-day notice transfer period under SC DHHS Form 3229 "
        "(p. 1); Wyoming's transfer window before the first periodic review "
        "under WY POL M806 #6 (which tests the applicant's own resources at "
        "the review); Virginia's 90-day protected transfer period "
        "from approval under 12VAC30-110-860 and DMAS M1480.240; and "
        "Pennsylvania's 90-day protected transfer period under 55 Pa. Code "
        "§ 178.125 and PA LTC Handbook 440.93). Callers must supply the state-determined protected amount "
        "only for months within the applicable transfer window; the screen "
        "caps this input at the modeled CSRA and does not independently "
        "adjudicate those state timing, written-intent, or community-spouse "
        "offset rules. A monthly formula resets this input to 0 in any "
        "month where it is not explicitly supplied so expired windows never "
        "carry forward into later months."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_1",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
        "https://ffic.myflfamilies.com/manual/1630.pdf#page=16",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=329896",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2600.pdf#page=72",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=55",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/ResourceAssessment.pdf#page=5",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://sdlegislature.gov/Rules/Administrative/67:46:07:08",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.506",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=24",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/035/",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=276",
        "https://ecom.wyo.gov/m800-resources/m806-assessing-spousal-resources",
        "https://law.lis.virginia.gov/admincode/title12/agency30/chapter110/section860/",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter178/s178.125.html",
    )

    def formula(person, period, parameters):
        # Reset monthly so an expired transfer-window allowance never carries into later months.
        return 0
