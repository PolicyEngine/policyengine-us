from policyengine_us.model_api import *


class ny_medicaid_excess_income_transition_month(Variable):
    value_type = int
    entity = Person
    label = (
        "Month of qualifying ADC-related earned income disregard in New York Medicaid"
    )
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.6",
        # PDF pages 111-112
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=111",
    )
    documentation = "Enter the one-based month of the qualifying disregard period after loss of low income family coverage. Leave at zero without confirmed entitlement."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
