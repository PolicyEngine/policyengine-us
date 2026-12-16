from policyengine_us.model_api import *


class ny_mbi_wpd_turns_age_limit_while_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Reaches the New York Medicaid Buy-In age limit this month while enrolled"
    definition_period = MONTH
    defined_for = StateCode.NY
    documentation = (
        "An existing authorization lasts through the birthday month. "
        "Annual age alone identifies neither the month nor prior enrollment."
    )
    reference = "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/04adm-5.pdf#page=8"

    def formula(person, period, parameters):
        # A birthday cannot carry forward to a later month.
        return False
