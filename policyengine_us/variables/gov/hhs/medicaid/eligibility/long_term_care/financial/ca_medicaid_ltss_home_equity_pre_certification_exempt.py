from policyengine_us.model_api import *


class ca_medicaid_ltss_home_equity_pre_certification_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "California Medi-Cal LTSS home equity pre-certification exemption"
    documentation = (
        "Informational flag for California state-law pre-certification under "
        "Cal. Welf. & Inst. Code § 14006.15 (AB 116 § 65). Under federal "
        "42 U.S.C. § 1396p(f), this state-law flag alone does NOT bypass the "
        "federal substantial home-equity bar; set "
        "medicaid_ltss_home_equity_hardship_waiver = True to represent a "
        "federally granted undue-hardship waiver."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB116",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
