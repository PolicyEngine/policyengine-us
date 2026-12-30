from policyengine_us.model_api import *


class nm_medicaid_worker_medigap(Variable):
    entity = Person
    value_type = bool
    label = "New Mexico WDI medigap status during the Medicare waiting period"
    definition_period = MONTH
    documentation = (
        "Report only a month in the 24-month Medicare waiting period after "
        "losing both SSI and Medicaid because of initial SSDI receipt. Stop "
        "at Medicare qualification. SSDI receipt alone does not establish "
        "this status."
    )
    reference = (
        "https://www.srca.nm.gov/wp-content/uploads/attachments/08.243.0400.pdf#page=1",
        "https://www.srca.nm.gov/wp-content/uploads/attachments/08.243.0600.pdf#page=1",
    )
    defined_for = StateCode.NM

    def formula(person, period, parameters):
        return False
