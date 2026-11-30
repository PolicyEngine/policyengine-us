from policyengine_us.model_api import *


class ma_eaedc_rest_home_daily_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC approved rest-home daily rate"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MA
    default_value = 0
    reference = "https://www.mass.gov/doc/eaedc-table-of-standards-of-assistance-as-referenced-at-106-cmr-704440-0/download#page=2"
    documentation = (
        "Enter the licensed rest home's approved public rate in dollars per day "
        "for each month the resident is charged the rate, no other Department "
        "mechanism pays it, and the resident is ineligible for other cash "
        "assistance. An omitted rate is zero."
    )

    # Calculate the requested month without carrying forward an earlier rate.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
