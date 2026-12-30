from policyengine_us.model_api import *


class medicaid_worker_buy_in_agency_charge(Variable):
    entity = Person
    value_type = float
    label = "Monthly Medicaid worker premium stated by the agency"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Use the official amount when the local schedule or case determination "
        "is required. A zero default does not establish that the agency waives "
        "premiums."
    )
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return 0
