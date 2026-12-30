from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.medically_needy._account import (
    monthly_account,
)


class ny_medicaid_excess_income_amount_due(Variable):
    value_type = float
    entity = Person
    label = (
        "New York Medicaid monthly excess remaining after accepted nonpayable credits"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        # PDF pages 200-202
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=200",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=13",
    )

    def formula(person, period, parameters):
        due, _, _, _ = monthly_account(person, period, parameters)
        return due
