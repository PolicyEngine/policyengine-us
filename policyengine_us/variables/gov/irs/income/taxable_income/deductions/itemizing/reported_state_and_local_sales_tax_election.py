from policyengine_us.model_api import *
from policyengine_us.tools.schedule_a_inputs import NO_REPORTED_ELECTION


class reported_state_and_local_sales_tax_election(Variable):
    value_type = int
    entity = TaxUnit
    definition_period = YEAR
    label = "Reported federal Schedule A sales tax election"
    hidden_input = True
    default_value = NO_REPORTED_ELECTION

    def formula(tax_unit, period, parameters):
        return NO_REPORTED_ELECTION
