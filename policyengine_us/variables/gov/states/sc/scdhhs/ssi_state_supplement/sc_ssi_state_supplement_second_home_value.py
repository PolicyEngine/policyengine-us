from policyengine_us.model_api import *
from policyengine_us.tools.sc_oss_inputs import MISSING_SC_OSS_BALANCE


class sc_ssi_state_supplement_second_home_value(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    default_value = MISSING_SC_OSS_BALANCE
    label = "Second home value at the start of the month for South Carolina OSS"

    def formula(person, period, parameters):
        return person.filled_array(MISSING_SC_OSS_BALANCE, dtype=np.float32)
