from policyengine_us.model_api import *


class ny_medicaid_ltss_is_ssi_or_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "New York Medicaid LTSS applicant eligible for SSI or qualifying state supplementation (SSP)"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a New York Article 28 institutional Medicaid applicant is "
        "eligible for federal SSI or qualifying New York State Supplementation "
        "(including before initial payment) under N.Y. Social Services Law "
        "§ 366(2)(a)(10), qualifying for the $55 personal needs allowance."
    )
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.9",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
