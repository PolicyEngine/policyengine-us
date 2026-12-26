from policyengine_us.model_api import *


class ok_ccs_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family is already enrolled in the Oklahoma Child Care Subsidy"
    documentation = (
        "Enter true for a family that is renewing, and false for a family "
        "that is applying. It defaults to false, so from February 2027 a "
        "family that applies gets the lower limit for new families. "
        "A family with an approval on record does not need this input. If its "
        "last application or renewal is recorded in ok_ccs_certified_assets and "
        "it passed every test in that month, the model counts it as enrolled. "
        "In the later months of that approval, the family stays eligible up to "
        "the Appendix C-4 limit, 85% of the state median income (45 CFR "
        "98.21(a)(1)). When the 12 months end with no renewal recorded, the "
        "model assumes that the family renews. If the family did not pass, it "
        "is a new applicant in the months that follow. The model follows the "
        "months recorded since February 2025. "
        "For a family that left the program and applies again, record both "
        "months. A month recorded 2 to 10 months after the last application or "
        "renewal, recorded or assumed, counts as a new application, because no "
        "renewal is due then (OAC 340:40-9-1(b)). A family that was over the "
        "Appendix C-4 limit for two months in a row also has to apply again (OAC "
        "340:40-3-1(a)(1)(B)). If the family was still enrolled, for example "
        "because it renewed early to match the dates of its food benefits, enter "
        "true for that month. "
        "The model reads this input in the month of an application or renewal, "
        "and in every month for a family with no approval on record. An entry "
        "for one family sets this input for every family in the simulation "
        "from that month on, and families without an entry in that month get "
        "false. So in each month with an entry, enter true again for every "
        "family that is still enrolled. After a refusal, enter false."
    )
    defined_for = StateCode.OK
    reference = (
        "https://oklahoma.gov/okdhs/newsroom/2026/september/comm252026.html",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)",
        "https://www.law.cornell.edu/regulations/oklahoma/Okla-Admin-Code-SS-340-40-3-1",
        "https://www.law.cornell.edu/regulations/oklahoma/Okla-Admin-Code-SS-340-40-9-1",
    )
