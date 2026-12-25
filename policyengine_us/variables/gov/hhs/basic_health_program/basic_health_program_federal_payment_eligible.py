from policyengine_us.model_api import *


class basic_health_program_federal_payment_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Basic Health Program enrollee counted in the federal payment"
    definition_period = YEAR
    defined_for = "basic_health_program_enrolled"
    reference = (
        "https://uscode.house.gov/us/usc/t42/s18051/#d-3-A-i",
        # From 2027, lawfully present enrollees who are not "eligible aliens"
        # stay enrolled but bring no federal payment.
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib092326.pdf#page=2",
        "https://www.govinfo.gov/content/pkg/FR-2026-05-20/pdf/2026-10050.pdf#page=8",
    )

    def formula(person, period, parameters):
        # The payment is 95 percent of the premium tax credit the enrollee
        # would have got, so the credit's immigration status test applies.
        return person("is_aca_ptc_immigration_status_eligible", period)
