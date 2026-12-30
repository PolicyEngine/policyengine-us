from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)


class is_federal_medicaid_immigration_status_eligible_monthly(Variable):
    value_type = bool
    entity = Person
    label = "Immigration status permits federal Medicaid matching this month"
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396b/#v",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=4",
    )
    documentation = (
        "Full-scope Medicaid only. Apply the effective status list to "
        "annual status information, preserving the lawfully residing option. "
        "Emergency services are funded separately under section 1903(v)(2)."
    )

    def formula(person, period, parameters):
        return federal_medicaid_immigration_status_eligible(person, period, parameters)
