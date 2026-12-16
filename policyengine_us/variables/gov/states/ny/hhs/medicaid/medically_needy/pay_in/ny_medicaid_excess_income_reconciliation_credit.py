from policyengine_us.model_api import *


class ny_medicaid_excess_income_reconciliation_credit(Variable):
    value_type = float
    entity = Person
    label = "New York Medicaid district credit newly issued for pay-in exceeding paid claims"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=17",
    )
    documentation = "Enter the new unused claim reconciliation credit once. Do not enter a cash refund. Credits for subsequent noncovered bills are separate and expire on a break in eligibility."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
