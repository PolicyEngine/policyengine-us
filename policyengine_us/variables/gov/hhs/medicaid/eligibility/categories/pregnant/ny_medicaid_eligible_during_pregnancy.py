from policyengine_us.model_api import *


class ny_medicaid_eligible_during_pregnancy(Variable):
    value_type = bool
    entity = Person
    label = "New York Medicaid eligibility established during the pregnancy"
    definition_period = YEAR
    documentation = (
        "Eligible on at least one day of the pregnancy under New York Social "
        "Services Law 366(1)(b)(2) or (4). Report this for the pregnancy "
        "corresponding to count_days_postpartum. For the 2023 transition, "
        "report eligibility under the extended rule only from March 1."
    )
    reference = "https://www.nysenate.gov/legislation/laws/SOS/366"
