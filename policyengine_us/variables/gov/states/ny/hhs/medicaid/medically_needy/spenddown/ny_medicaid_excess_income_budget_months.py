from policyengine_us.model_api import *


class ny_medicaid_excess_income_budget_months(Variable):
    value_type = int
    entity = Person
    label = "Number of months in a new New York Medicaid excess income budget period"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=7",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=202",
    )
    documentation = "Enter one to six only in the first month of the elected district period. Include the hospitalization month in an inpatient period. Use zero outside the start of an election."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
