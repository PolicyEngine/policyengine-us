from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class ut_ccap_annual_hours_reported(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Annual weekly care hours supplied for this child"

    def formula(person, period, parameters):
        simulation = person.simulation
        # A survey array does not identify which children reported zero hours.
        return not simulation.is_over_dataset and has_input_for_period(
            simulation, "childcare_hours_per_week", period
        )
