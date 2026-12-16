from policyengine_us.model_api import *


class ny_medicaid_excess_income_care_expense(Variable):
    value_type = float
    entity = Person
    label = "New York Medicaid work-related care paid for this dependent"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.6",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=113",
    )
    documentation = "Report the out-of-pocket care paid by a working household member for this dependent child or incapacitated adult in the home, before the cap. Exclude subsidies."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
