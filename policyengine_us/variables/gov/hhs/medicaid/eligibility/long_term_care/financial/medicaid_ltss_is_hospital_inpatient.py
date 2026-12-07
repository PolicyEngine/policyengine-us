from policyengine_us.model_api import *


class medicaid_ltss_is_hospital_inpatient(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS applicant is an acute or general hospital inpatient"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags an institutionalized applicant whose stay is in an acute, "
        "general, or Class A special hospital rather than a nursing facility "
        "or ICF-IID. New Jersey excludes general and Class A special "
        "hospitals from its 300% institutional special income cap under "
        "N.J.A.C. 10:71-3.14(e) (failing closed as UNMODELED). Colorado "
        "allows under-cap hospital stays under 10 CCR 2505-10 § 8.100.7.A "
        "but excludes hospital stays from the over-cap Income Trust route "
        "under 10 CCR 2505-10 § 8.100.7.A.2.e. Georgia's acute-only "
        "Hospital COA (§ 2137) is exempt from the LTSS home-equity bar "
        "under § 2316 and fails closed as UNMODELED here so acute hospital "
        "applicants are not misclassified against the LTSS home-equity "
        "screen. Idaho restricts its 300% long-term care pathway to "
        "nursing facilities and ICF/IIDs so active acute-only hospital "
        "stays fail closed as UNMODELED; under federal statute-first "
        "42 CFR 435.622(c) and CMS MACPro IG p. 2 (overriding IDAPA "
        "16.03.05.735.03; see us-id:medicaid-ltss-hospital-to-nf-30-day-period), "
        "continuous hospital days immediately preceding a nursing-facility "
        "transfer count toward the 30-day institutional period, so callers "
        "who have transitioned to a nursing facility leave this flag false. "
        "In Kentucky, certified hospital swing beds providing "
        "nursing-facility level of care are classified as nursing facilities "
        "(907 KAR 1:022 § 1(10)(b)), so callers must leave this flag False "
        "for KY swing-bed nursing residents and set it True only for "
        "acute-care hospital stays exempt from the § 1396p(f) home-equity "
        "bar under 907 KAR 20:025 § 1(4)."
    )
    reference = (
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_71%20%20MEDICAID%20ONLY.PDF#page=101",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2137/",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=53",
        "https://www.medicaid.gov/resources-for-states/downloads/macpro-ig-individuals-in-institutions-eligible-under-a-special-income-level.pdf#page=2",
    )
