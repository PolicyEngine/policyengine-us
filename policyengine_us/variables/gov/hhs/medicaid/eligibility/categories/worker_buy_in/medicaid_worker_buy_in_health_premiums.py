from policyengine_us.model_api import *


class medicaid_worker_buy_in_health_premiums(Variable):
    entity = Person
    value_type = float
    label = "Applicable health premiums deducted from the state buy-in charge"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Report only insurance costs allowed by the state after excluding any "
        "amounts already used in the income calculation. For Maryland EID "
        "report each payer's documented out-of-pocket premium for current "
        "employer-sponsored insurance covering the applicant. Report each "
        "payment once, on the person paying it."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.41/index.full.html",
    )

    def formula(person, period, parameters):
        return 0
