from policyengine_us.model_api import *


class ca_medicaid_ltss_home_equity_pre_certification_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "California Medi-Cal LTSS home equity pre-certification exemption"
    documentation = (
        "Whether the California Medi-Cal applicant is exempt from the "
        "Cal. Welf. & Inst. Code § 14006.15 home-equity limit under statutory "
        "pre-certification or other state-law exceptions (AB 116 § 65)."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB116",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
