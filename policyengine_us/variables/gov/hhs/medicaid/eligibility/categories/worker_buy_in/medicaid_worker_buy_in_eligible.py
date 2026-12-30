from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    eligible,
)


class medicaid_worker_buy_in_eligible(Variable):
    entity = Person
    value_type = bool
    label = "Meets the state worker buy-in screen before other categories and take-up"
    definition_period = MONTH
    documentation = (
        "This is the financial and categorical screen for states using the "
        "shared worker schedules. California, Illinois, Mississippi, New York "
        "and Texas retain their program-specific formulas. Ordinary employment "
        "verification and medical findings must be supplied for the person. "
        "Report custody in each month as an inmate of a public institution "
        "for Maryland EID under COMAR 10.09.41.03B(4)(b)(ii)."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.41/index.full.html",
    )

    def formula(person, period, parameters):
        return eligible(person, period, parameters)
