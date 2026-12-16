from policyengine_us.model_api import *


class ny_mbi_wpd_pass_income(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD income set aside under an approved Plan to Achieve Self-Support"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=155"
