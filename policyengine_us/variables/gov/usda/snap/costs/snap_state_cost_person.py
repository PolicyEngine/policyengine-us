from policyengine_us.model_api import *


class snap_state_cost_person(Variable):
    value_type = float
    entity = Person
    label = "Per-capita SNAP state cost"
    documentation = (
        "Per-capita portion of the SPM unit's SNAP benefits borne by the state."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t7/s2013/"

    def formula(person, period, parameters):
        cost = person.spm_unit("snap_state_cost", period)
        return cost / person.spm_unit.nb_persons()
