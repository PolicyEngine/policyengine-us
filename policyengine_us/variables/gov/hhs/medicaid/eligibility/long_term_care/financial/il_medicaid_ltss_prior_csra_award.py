from policyengine_us.model_api import *


class il_medicaid_ltss_prior_csra_award(Variable):
    value_type = float
    entity = Person
    label = "Illinois established prior-year community spouse resource allowance"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional previously established Illinois Community Spouse Resource "
        "Allowance (CSRA) carried into a continuing institutional determination "
        "(for example, $135,648 established in December 2025 under Illinois HFS "
        "notice PRN260122A). When nonnegative on a continuing case "
        "(medicaid_ltss_is_initial_eligibility_determination = False), caps the "
        "Illinois CSRA and continuing transfer-window protection at the "
        "established award rather than substituting the current year's indexed "
        "amount ($143,172 in 2026). Defaults to -1 (when omitted on a continuing "
        "case, PolicyEngine also checks whether an earlier initial-determination "
        "month was supplied in the simulation and looks up Illinois's CSRA for "
        "that year before falling back to the current year)."
    )
    reference = (
        "https://hfs.illinois.gov/medicalproviders/notices/notice.prn260122a.html",
        "https://www.medicaid.gov/medicaid/spa/downloads/IL-23-0009.pdf#page=5",
    )
