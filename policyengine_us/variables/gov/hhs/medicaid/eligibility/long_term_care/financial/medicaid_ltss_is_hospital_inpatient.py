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
        "under 10 CCR 2505-10 § 8.100.7.E.6.a.i.a."
    )
    reference = (
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_71%20%20MEDICAID%20ONLY.PDF#page=101",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
    )
