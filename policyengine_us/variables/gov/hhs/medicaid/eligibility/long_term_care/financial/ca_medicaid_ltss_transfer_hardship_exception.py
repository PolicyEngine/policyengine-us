from policyengine_us.model_api import *


class ca_medicaid_ltss_transfer_hardship_exception(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "California Medi-Cal LTSS spousal undue-hardship or transfer exception"
    documentation = (
        "Whether a California spousal-impoverishment applicant or continuing "
        "beneficiary qualifies for an initial undue-hardship exception for "
        "unavailable spousal assets (42 U.S.C. § 1396r-5(c)(3)(C); DHCS ACWDL "
        "90-01 p. 100) or the continuing transfer-window expiry hardship / "
        "good-faith exception (DHCS ACWDL 26-02 p. 3)."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_3_C",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c90-01.pdf#page=100",
        "https://www.dhcs.ca.gov/wp-content/uploads/2026/04/26-02.pdf#page=3",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
