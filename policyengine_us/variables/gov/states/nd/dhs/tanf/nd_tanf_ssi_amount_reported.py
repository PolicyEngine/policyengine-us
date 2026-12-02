from policyengine_us.model_api import *


class nd_tanf_ssi_amount_reported(Variable):
    value_type = bool
    entity = Person
    label = "SSI amount reported for North Dakota TANF"
    definition_period = MONTH

    def formula(person, period, parameters):
        # Direct array inputs supply an amount for every person.
        simulation = person.simulation
        holder = simulation.get_holder("ssi")
        return person.filled_array(
            period in holder.get_input_periods(simulation.branch_name)
        )
