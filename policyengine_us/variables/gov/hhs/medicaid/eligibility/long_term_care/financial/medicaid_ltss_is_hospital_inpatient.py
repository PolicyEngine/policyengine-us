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
        "nursing facilities and ICF/IIDs and does not begin the 30-day "
        "period in a hospital (IDAPA 16.03.05.720 and .735.03), so "
        "hospital stays fail closed as UNMODELED. For South Carolina, "
        "acute-care hospital inpatients are exempt from the LTSS home-equity "
        "bar and ineligible for a QIT (SC MPPM 304.19.01), whereas hospital "
        "swing-bed nursing-facility services remain LTSS subject to the "
        "home-equity bar (42 USC 1396p(f)(1)(A); swing-bed NF classification "
        "per SC Nursing Facility Services Provider Manual printed pp. 1 and "
        "13, PDF pp. 4 and 16) and QIT-eligible: "
        "set medicaid_ltss_is_hospital_inpatient=True with the default "
        "sc_medicaid_ltss_is_acute_care_only_hospital_stay=True for acute-care-only "
        "stays, or set sc_medicaid_ltss_is_acute_care_only_hospital_stay=False "
        "for hospital swing-bed nursing-facility stays."
    )
    reference = (
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_71%20%20MEDICAID%20ONLY.PDF#page=101",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2137/",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=53",
        # SC Nursing Facility Services Provider Manual, PDF pages 4 and 16 (printed pp. 1 and 13).
        "https://provider.scdhhs.gov/internet/pdf/manuals/Nursing/Manual.pdf#page=4",
        "https://provider.scdhhs.gov/internet/pdf/manuals/Nursing/Manual.pdf#page=16",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396p.htm",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month hospital flag from carrying into later NF months.
        return False
