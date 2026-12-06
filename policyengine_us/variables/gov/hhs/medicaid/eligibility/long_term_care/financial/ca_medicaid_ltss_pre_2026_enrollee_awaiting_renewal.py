from policyengine_us.model_api import *


class ca_medicaid_ltss_pre_2026_enrollee_awaiting_renewal(Variable):
    value_type = bool
    entity = Person
    label = "California Medi-Cal pre-2026 enrollee awaiting post-2025 renewal or change-in-circumstance asset review"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True in a 2026+ month when an existing pre-January 1, 2026 Medi-Cal "
        "beneficiary has not yet reached their first post-2025 annual renewal "
        "or qualifying change-in-circumstance review under DHCS ACWDL 25-14 "
        "(p. 2), so the reinstated $130,000 asset test does not yet apply."
    )
    reference = ("https://www.dhcs.ca.gov/wp-content/uploads/2025/10/25-14.pdf#page=2",)

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
