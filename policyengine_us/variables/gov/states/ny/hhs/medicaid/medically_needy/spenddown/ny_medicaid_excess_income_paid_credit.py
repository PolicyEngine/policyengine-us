from policyengine_us.model_api import *


class ny_medicaid_excess_income_paid_credit(Variable):
    value_type = float
    entity = Person
    label = "New York Medicaid newly accepted paid bill credit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 200-201
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=200",
        # PDF pages 12-13
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=12",
    )
    documentation = "Enter only the new net paid amount accepted for carryover in the first allowed month. Include eligible public payments. Omit liability already used, covered bills and premiums already deducted."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
