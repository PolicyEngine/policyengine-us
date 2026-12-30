from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_premium import (
    quote,
)


class medicaid_worker_buy_in_premium(Variable):
    entity = Person
    value_type = float
    label = "Monthly Medicaid worker buy-in quote before enrollment"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Use the individualized state determination when a separate medically "
        "improved worker, grace period, tribal waiver, health insurance "
        "adjustment or cost cap applies. Report continuing months and reviews to carry earlier assessments through the current award."
    )
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return quote(person, period, parameters)
