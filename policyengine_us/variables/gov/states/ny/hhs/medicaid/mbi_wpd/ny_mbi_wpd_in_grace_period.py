from policyengine_us.model_api import *


class ny_mbi_wpd_in_grace_period(Variable):
    value_type = bool
    entity = Person
    label = "New York MBI-WPD recipient in an approved work or medical grace period"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 9-12
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/04adm-5.pdf#page=9",
        # PDF pages 5-6
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/10adm-2.pdf#page=5",
    )

    def formula(person, period, parameters):
        # Report only approved months. Neither a job loss nor low pay by
        # itself establishes a district-approved grace period.
        return False
