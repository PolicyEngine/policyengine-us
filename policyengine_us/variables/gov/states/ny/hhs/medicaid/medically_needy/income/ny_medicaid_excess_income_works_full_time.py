from policyengine_us.model_api import *


class ny_medicaid_excess_income_works_full_time(Variable):
    value_type = bool
    entity = Person
    label = "Full-time work for the New York Medicaid family student earnings test"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.6",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=103",
    )
    documentation = "Report full-time employment by month. Summer jobs classified as seasonal are part-time for this test."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return False
