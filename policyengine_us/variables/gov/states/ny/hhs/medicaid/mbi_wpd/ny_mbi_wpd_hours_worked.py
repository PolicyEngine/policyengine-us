from policyengine_us.model_api import *


class ny_mbi_wpd_hours_worked(Variable):
    value_type = float
    entity = Person
    label = "Hours worked this month for the New York Medicaid Buy-In work test"
    unit = "hour"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/10adm-2.pdf#page=4"

    def formula(person, period, parameters):
        # Use the model's average only in months without actual hours.
        return person("monthly_hours_worked", period.this_year)
