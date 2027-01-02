from policyengine_us.model_api import *


class hi_ui_waiting_week_served(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii UI waiting week served before this period"
    documentation = (
        "For an open claim with zero benefits already paid, enter true if "
        "the claimant already served the unpaid waiting week."
    )
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm"

    def calculate_output(simulation, variable_name, period):
        # Waiting history belongs only to this claim and period.
        return simulation.calculate(variable_name, period)
