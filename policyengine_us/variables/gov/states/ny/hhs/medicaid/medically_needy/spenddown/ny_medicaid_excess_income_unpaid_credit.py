from policyengine_us.model_api import *


class ny_medicaid_excess_income_unpaid_credit(Variable):
    value_type = float
    entity = Person
    label = "New York Medicaid newly accepted viable unpaid bill credit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 200-201
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=200",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=13",
    )
    documentation = "Enter the unused, legally collectible nonpayable balance once, in the month the district starts applying it. Exclude amounts entered in the other expense fields."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
