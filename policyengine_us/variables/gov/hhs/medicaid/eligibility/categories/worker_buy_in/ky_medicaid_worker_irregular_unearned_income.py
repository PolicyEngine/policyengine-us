from policyengine_us.model_api import *


class ky_medicaid_worker_irregular_unearned_income(Variable):
    entity = Person
    value_type = bool
    label = "Kentucky worker has irregular unearned income"
    definition_period = MONTH
    documentation = (
        "Report when Kentucky applies the three-month irregular income rule "
        "to this person's unearned income. Supply actual receipts for each of "
        "the three prior calendar months, including zero amounts. For mixed "
        "regular and irregular receipts in this category, use the assessed "
        "budget."
    )
    reference = "https://www.medicaid.gov/medicaid/spa/downloads/KY-25-0001.pdf#page=85"
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        return False
