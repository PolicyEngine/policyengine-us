from policyengine_us.model_api import *


class ne_medicaid_ltss_exiting_spousal_impoverishment(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska both-institutionalized couple exiting spousal impoverishment"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether a Nebraska married couple with both spouses in institutional "
        "care is transitioning out of spousal impoverishment coverage under "
        "477 Neb. Admin. Code ch. 26 § 003.03(D), which requires BOTH spouses "
        "to reduce countable resources to <= $4,000 before EITHER qualifies "
        "(allowing [$4,000, $4,000] -> [True, True], while [$4,001, $3,998] "
        "returns [False, False]). When False (default), the general "
        "living-apart dual-institutional rule in 477 Neb. Admin. Code ch. 24 "
        "§ 001.02B4 applies: each spouse is evaluated individually against "
        "their own $4,000 resource limit, subject to combined countable "
        "resources strictly below $8,000 (e.g., [$4,001, $3,998] returns "
        "[False, True]). Resets to False in unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-24-SS-001",
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-26-SS-003",
    )

    def formula(person, period, parameters):
        return False
