from policyengine_us.model_api import *


class medicaid_worker_buy_in_hours(Variable):
    entity = Person
    value_type = float
    label = "Monthly hours of paid employment for the Medicaid worker buy-in"
    definition_period = MONTH
    unit = "hour"
    documentation = "Supply actual hours if they differ from the annual average."
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return max_(
            person("weekly_hours_worked", period.this_year)
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR,
            0,
        )
