from policyengine_us.model_api import *


class second_home_is_out_of_state(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Second home is outside the filer's state of residence"
    definition_period = YEAR
    default_value = False
    reference = "https://www.revenue.wi.gov/TaxForms2026/2026-Form1-inst.pdf#page=16"
