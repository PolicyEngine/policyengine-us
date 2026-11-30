from policyengine_us.model_api import *
from policyengine_us.tools.schedule_a_inputs import NO_REPORTED_TAX


class reported_state_and_local_sales_or_income_tax(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Reported combined state and local sales or income tax"
    unit = USD
    hidden_input = True
    default_value = NO_REPORTED_TAX

    def formula(tax_unit, period, parameters):
        # A missing report applies only to this return and year.
        return NO_REPORTED_TAX
