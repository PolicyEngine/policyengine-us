from policyengine_us.model_api import *
from policyengine_us.tools.sc_oss_inputs import SSI_QUARTERS


class sc_ssi_state_supplement_credited_quarters(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Credited SSI qualifying quarters for South Carolina OSS"
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0500502135"

    def formula(person, period, parameters):
        quarters = person(SSI_QUARTERS, period)
        if has_input_for_period(person.simulation, SSI_QUARTERS, period):
            return quarters
        return person.filled_array(0, dtype=int)
