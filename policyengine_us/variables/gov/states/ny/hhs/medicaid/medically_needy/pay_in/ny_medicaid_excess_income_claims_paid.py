from policyengine_us.model_api import *


class ny_medicaid_excess_income_claims_paid(Variable):
    value_type = float
    entity = Person
    label = "New York Medicaid claims paid in the pay-in accounting month"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=8",
    )
    documentation = "Report all actual Medicaid payments for services in the covered month, including payments outside the automated claims system."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
